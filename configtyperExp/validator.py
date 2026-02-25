from dataclasses import dataclass, fields, MISSING, is_dataclass
from typing import (
    get_origin,
    get_args,
    Union,
    Optional,
    Callable,
    Any,
)
import re


# ==============================
# Errors
# ==============================

class ValidationError(Exception):
    def __init__(self, errors: list[dict]):
        self.errors = errors
        super().__init__(self.format_errors())

    def format_errors(self):
        lines = []
        for err in self.errors:
            lines.append(
                f"[{err['path']}] {err['message']} (value={err.get('value')})"
            )
        return "\n".join(lines)


# ==============================
# Field Metadata
# ==============================

@dataclass
class FieldInfo:
    default: Any = MISSING
    min: Any = None
    max: Any = None
    regex: str | None = None
    strict: bool = False


def Field(
    *,
    default=MISSING,
    min=None,
    max=None,
    regex=None,
    strict=False
):
    return FieldInfo(
        default=default,
        min=min,
        max=max,
        regex=regex,
        strict=strict,
    )


# ==============================
# Decorators
# ==============================

def field_validator(*field_names):
    def wrapper(func):
        func.__field_validator__ = field_names
        return func
    return wrapper


def root_validator(func):
    func.__root_validator__ = True
    return func


# ==============================
# Base Model
# ==============================

class BaseModel:

    __strict__ = False
    __extra__ = "forbid"  # forbid | ignore | allow
    __frozen__ = False

    def __init_subclass__(cls):
        cls.__field_validators__ = {}
        cls.__root_validators__ = []

        for name, attr in cls.__dict__.items():
            if hasattr(attr, "__field_validator__"):
                for field in attr.__field_validator__:
                    cls.__field_validators__.setdefault(field, []).append(attr)

            if hasattr(attr, "__root_validator__"):
                cls.__root_validators__.append(attr)

    @classmethod
    def validate(cls, data: dict):
        annotations = getattr(cls, "__annotations__", {})
        values = {}
        errors = []

        for name, typ in annotations.items():
            raw_value = data.get(name, ...)
            default = getattr(cls, name, ...)

            if raw_value is ...:
                if default is not ...:
                    values[name] = default
                else:
                    errors.append({
                        "path": name,
                        "message": "Field required"
                    })
                continue

            # Find compiled validator
            validator = next((fn for n, fn in cls.__field_graph__ if n == name), None)

            if validator is None:
                # No validator, just assign raw
                values[name] = raw_value
                continue

            try:
                validated = validator(raw_value)
                values[name] = validated
            except Exception as e:
                errors.append({
                    "path": name,
                    "message": str(e),
                    "value": raw_value
                })

        if errors:
            raise ValidationError(errors)

        # Create instance and assign all fields (primitives + nested)
        obj = cls.__new__(cls)
        for k, v in values.items():
            setattr(obj, k, v)

        return obj

    @classmethod
    def _validate_type(cls, name, typ, value, field_meta):
        origin = get_origin(typ)
        args = get_args(typ)

        # Union / Optional
        if origin is Union:
            for arg in args:
                try:
                    return cls._validate_type(name, arg, value, field_meta)
                except:
                    continue
            raise TypeError(f"Invalid union type for field")

        # List
        if origin is list:
            if not isinstance(value, list):
                raise TypeError("Expected list")
            return [
                cls._validate_type(name, args[0], v, field_meta)
                for v in value
            ]

        # Dict
        if origin is dict:
            if not isinstance(value, dict):
                raise TypeError("Expected dict")
            return {
                k: cls._validate_type(name, args[1], v, field_meta)
                for k, v in value.items()
            }

        # Nested model
        if isinstance(typ, type) and issubclass(typ, BaseModel):
            if not isinstance(value, dict):
                raise TypeError("Expected object")
            return typ.validate(value)

        # Strict mode
        if field_meta and field_meta.strict:
            if not isinstance(value, typ):
                raise TypeError("Strict type mismatch")
            validated = value
        else:
            validated = typ(value)

        # Constraints
        if field_meta:
            if field_meta.min is not None and validated < field_meta.min:
                raise ValueError("Value below minimum")

            if field_meta.max is not None and validated > field_meta.max:
                raise ValueError("Value above maximum")

            if field_meta.regex:
                if not re.match(field_meta.regex, str(validated)):
                    raise ValueError("Regex constraint failed")

        return validated

    def model_dump(self):
        return {
            k: getattr(self, k)
            for k in self.__annotations__
        }

    def __setattr__(self, key, value):
        if getattr(self, "__frozen_instance__", False):
            raise TypeError("Model is frozen")
        super().__setattr__(key, value)