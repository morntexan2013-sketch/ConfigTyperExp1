import configparser
from pathlib import Path


# =============================
# 🔌 PUBLIC ENTRY POINT
# =============================

def load_file(path: Path) -> dict:
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(path)

    suffix = path.suffix.lower()

    if suffix == ".ini":
        return load_ini(path)

    elif suffix == ".dat":
        return load_dat(path)

    else:
        raise ValueError(f"Unsupported config format: {suffix}")


# =============================
# 📄 INI LOADER (Nested)
# =============================

def load_ini(path: Path) -> dict:
    parser = configparser.ConfigParser()
    parser.read(path)

    data = {}

    for section in parser.sections():
        data[section] = {}

        for key, value in parser[section].items():
            data[section][key] = value

    return data


# =============================
# 📦 DAT LOADER (Flat)
# =============================

def load_dat(path: Path) -> dict:
    """
    Simple key=value parser.
    Supports:
        key=value
        key = value
    Ignores blank lines and comments (# or ;)
    """

    data = {}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#") or line.startswith(";"):
                continue

            if "=" not in line:
                raise ValueError(f"Invalid line in .dat file: {line}")

            key, value = map(str.strip, line.split("=", 1))
            data[key] = value

    return data