class ConfigValidationError(Exception):
    def __init__(self, message: str, path: str | None = None):
        if path:
            super().__init__(f"[{path}] {message}")
        else:
            super().__init__(message)