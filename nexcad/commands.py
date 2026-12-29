"""Input validation. No FreeCAD imports, so it can be tested anywhere."""
import math
import re

MAX_SIZE_MM = 10000.0  # assumed sanity limit, not an engineering rule


def validate_dimension(name, value):
    """Return value as a float in mm, or raise ValueError."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be greater than 0 mm, got {value}")
    if value > MAX_SIZE_MM:
        raise ValueError(f"{name} is above the {MAX_SIZE_MM:g} mm limit: {value}")
    return float(value)


def validate_shaft(diameter, length):
    return (validate_dimension("diameter", diameter),
            validate_dimension("length", length))


USAGE = "Type: shaft d=20 l=100   (d = diameter, l = length, in mm)"


def parse_command(text):
    """Turn 'shaft d=20 l=100' into (diameter, length), or raise ValueError."""
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    if not words or words[0] != "shaft":
        raise ValueError(USAGE)
    values = {}
    for word in words[1:]:
        match = re.fullmatch(r"(d|l)=(-?\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] in values:
            raise ValueError(f"Cannot use '{word}'. {USAGE}")
        values[match[1]] = float(match[2])
    if set(values) != {"d", "l"}:
        raise ValueError(f"Both d and l are needed. {USAGE}")
    return validate_shaft(values["d"], values["l"])
