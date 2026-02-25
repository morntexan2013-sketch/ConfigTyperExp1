import configparser
from pathlib import Path
from typing import get_origin, get_args, Union, Optional, Any
import ast
import json


class ValidationError(Exception):
    pass


# =============================
# 🔌 LOADER BACKENDS
# =============================

def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def load_ini(path: Path) -> dict:
    parser = configparser.ConfigParser()
    parser.read(path)

    data = {}

    for section in parser.sections():
        section_dict = {}
        for key, value in parser[section].items():
            section_dict[key] = value
        data[section] = section_dict

    return data

def unflatten(raw: dict) -> dict:
    """
    Converts flat keys with dots into nested dicts.
    E.g. {"server.debug": "true"} → {"server": {"debug": "true"}}
    """
    nested = {}
    for key, value in raw.items():
        parts = key.split(".")
        d = nested
        for part in parts[:-1]:
            d = d.setdefault(part, {})
        d[parts[-1]] = value
    return nested


def load_dat(path: Path) -> dict:
    """
    Simple key=value parser.
    Supports:
        key=value
        key = value
    Ignores comments (# or ;)
    """
    data = {}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#") or line.startswith(";"):
                continue

            if "=" not in line:
                raise ValidationError(f"Invalid line in .dat file: {line}")

            key, value = map(str.strip, line.split("=", 1))
            data[key] = value

    return data


# =============================
# 🧠 TYPE COERCION ENGINE
# =============================

def parse_value(value: str, expected_type: Any):
    origin = get_origin(expected_type)
    args = get_args(expected_type)

    # Optional[T]
    if origin is Union and type(None) in args:
        non_none = [a for a in args if a is not type(None)][0]
        if value.lower() in ("none", "null", ""):
            return None
        return parse_value(value, non_none)

    # Union
    if origin is Union:
        for arg in args:
            try:
                return parse_value(value, arg)
            except Exception:
                continue
        raise ValidationError(f"Value '{value}' does not match any type in {args}")

    # List[T]
    if origin is list:
        inner = args[0]
        try:
            parsed = ast.literal_eval(value)
        except Exception:
            raise ValidationError(f"Invalid list format: {value}")

        if not isinstance(parsed, list):
            raise ValidationError(f"Expected list but got: {parsed}")

        return [parse_value(str(item), inner) for item in parsed]

    # Primitive types
    if expected_type is bool:
        if value.lower() in ("true", "1", "yes", "on"):
            return True
        if value.lower() in ("false", "0", "no", "off"):
            return False
        raise ValidationError(f"Invalid boolean: {value}")

    if expected_type is int:
        return int(value)

    if expected_type is float:
        return float(value)

    if expected_type is str:
        return value

    raise ValidationError(f"Unsupported type: {expected_type}")


# =============================
# 🏗 CONFIG BASE CLASS
# =============================

class Config:
    def __init__(self, **kwargs):
        annotations = getattr(self.__class__, "__annotations__", {})

        for name, typ in annotations.items():
            if name not in kwargs:
                raise ValidationError(f"Missing config field: {name}")

            value = kwargs[name]

            # ⚡ Detect nested Config subclass
            if isinstance(typ, type) and issubclass(typ, Config):
                if not isinstance(value, dict):
                    raise ValidationError(f"Expected dict to build {typ} for '{name}'")
                value = typ(**value)  # recursive build

            else:
                # For primitives / lists / optional
                value = parse_value(str(value), typ)

            setattr(self, name, value)

        # Optional validate hook
        if hasattr(self, "validate"):
            self.validate()

    # 🔥 Main loader
    @classmethod
    def load(cls, path: str):
        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(path)

        if path.suffix.lower() == ".ini":
            raw = load_ini(path)  # nested already

        elif path.suffix.lower() == ".dat":
            raw = load_dat(path)
            raw = unflatten(raw)  # dot notation → nested

        elif path.suffix.lower() == ".json":
            raw = load_json(path)  # already nested

        else:
            raise ValidationError(f"Unsupported config format: {path.suffix}")

        return cls(**raw)