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


def parse_set(text):
    """Turn 'set d=25 l=120' (one or both) into (diameter or None, length or None)."""
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    help_text = "Type: set l=120  or  set d=25"
    if len(words) < 2 or words[0] != "set":
        raise ValueError(help_text)
    values = {}
    for word in words[1:]:
        match = re.fullmatch(r"(d|l)=(-?\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] in values:
            raise ValueError(f"Cannot use '{word}'. {help_text}")
        name = "diameter" if match[1] == "d" else "length"
        values[match[1]] = validate_dimension(name, float(match[2]))
    return values.get("d"), values.get("l")


PLATE_KEYS = ("l", "w", "t", "h", "e")
PLATE_NAMES = ("length", "width", "thickness", "hole diameter", "edge distance")
PLATE_USAGE = "Type: plate l=100 w=60 t=8 h=8 e=10"


def validate_plate(length, width, thickness, hole, edge):
    """Four corner holes. edge = distance from each edge to the hole centre."""
    values = [validate_dimension(n, v) for n, v in
              zip(PLATE_NAMES, (length, width, thickness, hole, edge))]
    length, width, thickness, hole, edge = values
    if edge <= hole / 2:
        raise ValueError("Holes break through the edge: edge distance must be "
                         f"more than {hole / 2:g} mm")
    if min(length, width) - 2 * edge <= hole:
        raise ValueError("Holes overlap: use smaller holes, a smaller edge "
                         "distance or a bigger plate")
    return tuple(values)


def plate_warning(hole, edge):
    if edge < 1.5 * hole:
        return (" Note: edge distance is under 1.5 x hole diameter, a common "
                "rule of thumb. This is not a strength check.")
    return ""


def parse_plate(text):
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    if not words or words[0] != "plate":
        raise ValueError(PLATE_USAGE)
    values = {}
    for word in words[1:]:
        match = re.fullmatch(r"([lwthe])=(-?\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] in values:
            raise ValueError(f"Cannot use '{word}'. {PLATE_USAGE}")
        values[match[1]] = float(match[2])
    if set(values) != set(PLATE_KEYS):
        raise ValueError(f"All five values are needed. {PLATE_USAGE}")
    return validate_plate(*(values[k] for k in PLATE_KEYS))
