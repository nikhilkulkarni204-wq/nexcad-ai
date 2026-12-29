"""Input validation. No FreeCAD imports, so it can be tested anywhere."""
import math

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
