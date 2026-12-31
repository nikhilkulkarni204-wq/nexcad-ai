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
    """Turn 'set l=140 h=10' into {'l': 140.0, 'h': 10.0}."""
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    help_text = "Shaft: set d=25 l=120. Plate: set l=140 w=80 t=10 h=10 e=15."
    if len(words) < 2 or words[0] != "set":
        raise ValueError(help_text)
    values = {}
    for word in words[1:]:
        match = re.fullmatch(r"([dlwthe])=(-?\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] in values:
            raise ValueError(f"Cannot use '{word}'. {help_text}")
        values[match[1]] = validate_dimension(match[1], float(match[2]))
    return values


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


KEY_KEYS = ("d", "l", "kw", "kd", "kl")
KEY_NAMES = ("diameter", "length", "keyway width", "keyway depth", "keyway length")
KEY_USAGE = "Type: shaft d=28 l=300 kw=8 kd=4 kl=50"
# (diameter up to, key width, depth in shaft): parallel keys, DIN 6885 style
USUAL_KEYS = ((8, 2, 1.2), (10, 3, 1.8), (12, 4, 2.5), (17, 5, 3), (22, 6, 3.5),
              (30, 8, 4), (38, 10, 5), (44, 12, 5), (50, 14, 5.5), (58, 16, 6),
              (65, 18, 7), (75, 20, 7.5))


def usual_key(diameter):
    if diameter > 6:
        for limit, width, depth in USUAL_KEYS:
            if diameter <= limit:
                return width, depth
    return None


def key_note(diameter, width, depth):
    size = usual_key(diameter)
    if size and size != (width, depth):
        return (f" Note: the usual keyway for this diameter is {size[0]:g} wide and "
                f"{size[1]:g} deep. Check your design data book.")
    return ""


def validate_keyway(diameter, length, width, depth, key_length):
    """One keyway open at the shaft end. depth is measured from the outer surface."""
    values = [validate_dimension(n, v) for n, v in
              zip(KEY_NAMES, (diameter, length, width, depth, key_length))]
    diameter, length, width, depth, key_length = values
    radius = diameter / 2
    if width >= diameter or depth >= radius:
        raise ValueError("The keyway must be narrower than the diameter and "
                         "shallower than the radius")
    if depth <= radius - math.sqrt(radius ** 2 - (width / 2) ** 2):
        raise ValueError("The keyway is too shallow for its width")
    if not width / 2 <= key_length < length:
        raise ValueError("Keyway length must be at least half its width and "
                         "shorter than the shaft")
    return tuple(values)


def parse_keyway(text):
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    if not words or words[0] != "shaft":
        raise ValueError(KEY_USAGE)
    values = {}
    for word in words[1:]:
        match = re.fullmatch(r"(d|l|kw|kd|kl)=(\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] in values:
            raise ValueError(f"Cannot use '{word}'. {KEY_USAGE}")
        values[match[1]] = float(match[2])
    if set(values) != set(KEY_KEYS):
        raise ValueError(f"All five values are needed. {KEY_USAGE}")
    return validate_keyway(*(values[k] for k in KEY_KEYS))


STEP_USAGE = "Type: steps 28x200 22x100   (diameter x length, from the bottom up)"


def validate_steps(sections):
    """sections: [(diameter, length), ...] from the bottom up."""
    if not 2 <= len(sections) <= 10:
        raise ValueError("A stepped shaft needs 2 to 10 sections")
    return [(validate_dimension("diameter", d), validate_dimension("length", l))
            for d, l in sections]


def parse_steps(text):
    words = text.strip().lower().split()
    if len(words) < 2 or words[0] != "steps":
        raise ValueError(STEP_USAGE)
    sections = []
    for word in words[1:]:
        match = re.fullmatch(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)", word)
        if not match:
            raise ValueError(f"Cannot use '{word}'. {STEP_USAGE}")
        sections.append((float(match[1]), float(match[2])))
    return validate_steps(sections)
