"""Plain English -> checked shaft command, using a local Ollama model."""
import json
import re
import urllib.request

from . import features
from .commands import (usual_key, validate_dimension, validate_keyway,
                       validate_plate, validate_steps)

MODEL = "qwen3.5:4b"
URL = "http://localhost:11434/api/chat"
SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["shaft", "modify", "unsupported"]},
        "diameter_mm": {"type": ["number", "null"]},
        "length_mm": {"type": ["number", "null"]},
    },
    "required": ["op", "diameter_mm", "length_mm"],
}
PROMPT = (
    "Extract a CAD request. op is 'shaft' only for one new plain solid cylinder, "
    "shaft, rod or pin. op is 'modify' only to change the diameter or length "
    "of an existing shaft ('make it...', 'change...'); leave the unchanged "
    "value null. Holes, hollow parts, steps, threads and other shapes are "
    "'unsupported'. Give values in mm (1 cm = 10, 1 inch = 25.4). "
    "diameter is twice the radius. If the user did not state a value, use null. "
    "Never guess."
)
FACTORS = {"": 1, "mm": 1, "cm": 10, "m": 1000, "inch": 25.4, "inches": 25.4, '"': 25.4}


NOT_YET = {
    "threads": r"thread(s|ed)?", "grooves": r"groov(e|es|ed)",
    "slots": r"slots?",
    "fillets": r"fillet(s|ed)?",
    "pockets": r"pockets?", "gears": r"gears?|teeth", "tapers": r"taper(s|ed)?", "bends": r"bends?|bent",
    "brackets": r"brackets?", "collars": r"collars?",
    "countersinks or counterbores": r"counter ?(sinks?|bores?|sunk)",
}


def check_supported(text):
    """Stop before the model can silently drop a feature we cannot build."""
    lower = text.lower()
    missing = [name for name, words in NOT_YET.items()
               if re.search(rf"\b({words})\b", lower)]
    if missing:
        raise ValueError(f"I can't make {', '.join(missing)} yet, so nothing was built.")


def check_all_used(numbers):
    """Every number typed must end up in the command."""
    if numbers:
        unused = ", ".join(f"{n:g}" for n in numbers)
        raise ValueError(f"I could not use these numbers: {unused}. Nothing was "
                         "built, so that no requirement is silently dropped.")


# "one" is left alone: "at one end" is not a dimension
NUMBER_WORDS = {w: n for n, w in enumerate(
    "two three four five six seven eight nine ten eleven twelve".split(), 2)}
ROUND_WORDS = (" For a round part (shaft, rod, pin, bar), 'thick', 'thickness', "
               "'wide', 'width', 'dia', '\u00d8' and misspellings of diameter all "
               "mean diameter.")


def normalize(text):
    """Rewrite everyday wording so the model and the number check both see digits."""
    text = text.lower()
    text = re.sub(r"\bmilli ?met(re|er)s?\b", "mm", text)
    text = re.sub(r"\bcenti ?met(re|er)s?\b", "cm", text)
    text = re.sub(r"\bhalf (a )?met(re|er)\b", "500 mm", text)
    text = re.sub(r"\ba met(re|er)\b", "1000 mm", text)
    text = re.sub(r"\bmet(re|er)s?\b", "m", text)
    text = re.sub(r"\b(" + "|".join(NUMBER_WORDS) + r")\b",
                  lambda m: str(NUMBER_WORDS[m[1]]), text)
    text = re.sub(r"(\d(?: ?(?:mm|cm|m))?) by (?=\d)", r"\1 x ", text)
    # a unit written once after "A x B x C" belongs to all three
    number = r"(\d+(?:\.\d+)?)"
    text = re.sub(rf"{number}\s*x\s*{number}\s*x\s*{number}\s*(mm|cm|m|inches|inch)\b",
                  r"\1 \4 x \2 \4 x \3 \4", text)
    # do the unit maths here, not in the model
    return re.sub(rf'{number}\s*(cm|m|inches|inch|")(?![a-z0-9])',
                  lambda m: f"{float(m[1]) * FACTORS[m[2]]:.10g} mm", text)


def ask_model(text, prompt=PROMPT, schema=SCHEMA):
    if prompt not in (PLATE_PROMPT, EDIT_PROMPT):
        prompt += ROUND_WORDS
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": text}],
        "format": schema,
        "think": False,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_ctx": 4096},
    }).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(json.load(response)["message"]["content"])
    except OSError as error:
        raise ValueError(f"Cannot reach Ollama. Is it running? ({error})")


def check_reply(text, reply):
    """Accept the model's values only if they come from numbers the user typed."""
    op = reply.get("op")
    if op not in ("shaft", "modify"):
        raise ValueError("Only a plain solid shaft is supported so far.")
    values = [reply.get("diameter_mm"), reply.get("length_mm")]
    lower = text.lower()
    if op == "modify":
        if (re.search(r"\b(longer|shorter|thicker|thinner|wider|narrower|bigger|"
                      r"smaller|more|less|by|double|twice|half|halve)\b", lower)
                or (re.search(r"\b(increase|decrease|reduce|add)\b", lower)
                    and not re.search(r"\bto\b", lower))):
            raise ValueError("Give the new size, for example 'make it 120 mm long'.")
        if values == [None, None]:
            raise ValueError("What should the new diameter or length be?")
    for name, value in zip(("diameter", "length"), values):
        if value is None and op == "shaft":
            raise ValueError(f"What {name} do you want? Add it and try again.")
    diameter, length = [None if v is None else validate_dimension(name, v)
                        for name, v in zip(("diameter", "length"), values)]

    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for name, value in (("diameter", diameter), ("length", length)):
        if value is None:
            continue
        options = [value]
        if name == "diameter" and "radius" in lower:
            options = [value / 2]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError(f"Could not find the {name} in your text. "
                             "State it with a number.")
        found.remove(match)  # one typed number cannot be used twice
    check_all_used(found)
    if op == "modify":
        return "set", diameter, length
    return diameter, length


PLATE_FIELDS = ("length_mm", "width_mm", "thickness_mm",
                "hole_diameter_mm", "edge_distance_mm")
PLATE_SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["plate", "unsupported"]},
        "hole_count": {"type": ["integer", "null"]},
        **{name: {"type": ["number", "null"]} for name in PLATE_FIELDS},
    },
    "required": ["op", "hole_count", *PLATE_FIELDS],
}
PLATE_PROMPT = (
    "Extract a CAD request. op is 'plate' only for a new flat rectangular plate "
    "with round through holes at its four corners. Bends, slots, pockets, "
    "countersinks, other hole positions or edits are 'unsupported'. In 'A x B x C' "
    "A is length, B is width, C is thickness. edge_distance_mm is from each edge "
    "to the hole centre. Give mm (1 cm = 10, 1 inch = 25.4). If the user did not "
    "state a value, use null. Never guess."
)


def check_plate(text, reply):
    lower = text.lower().replace("\u00d7", "x")
    if reply.get("op") != "plate":
        raise ValueError("Only a flat plate with four corner holes is supported.")
    if reply.get("hole_count") != 4 or not re.search(r"\b(four|4)\b", lower):
        raise ValueError("State that you want four holes.")
    if re.search(r"\bm\d+\b", lower):
        raise ValueError("Give the hole diameter in mm instead of a thread size.")
    values = [reply.get(name) for name in PLATE_FIELDS]
    labels = ("length", "width", "thickness", "hole diameter",
              "edge distance (edge to hole centre)")
    for label, value in zip(labels, values):
        if value is None:
            raise ValueError(f"What {label} do you want? Add it and try again.")
    values = validate_plate(*values)

    lower = re.sub(r"\b4\s+corners\b", "corners", lower)
    # remove the hole count, and copy a shared unit onto each part of A x B x C
    lower = re.sub(r"\b4\s*(?:x\s*)?(?=(?:\d+(?:\.\d+)?\s*mm\s+)?holes)", "", lower)
    lower = re.sub(r"(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|inches|inch)\b",
                   r"\1 \4 x \2 \4 x \3 \4", lower)
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for index, (label, value) in enumerate(zip(labels, values)):
        options = [value, value / 2] if index == 3 and "radius" in lower else [value]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError(f"Could not find the {label} in your text. "
                             "State it with a number.")
        found.remove(match)
    check_all_used(found)
    return ("plate", *values)


EDIT_NAMES = {"l": "length_mm", "w": "width_mm", "t": "thickness_mm",
              "h": "hole_diameter_mm", "e": "edge_distance_mm"}
EDIT_SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["edit", "unsupported"]},
        **{name: {"type": ["number", "null"]} for name in EDIT_NAMES.values()},
    },
    "required": ["op", *EDIT_NAMES.values()],
}
EDIT_PROMPT = (
    "The user is changing an existing rectangular plate with four corner holes. "
    "op is 'edit' if they change its length, width, thickness, hole diameter or "
    "edge distance (edge to hole centre); otherwise 'unsupported'. Fill only the "
    "values they change and use null for all others. Give mm (1 cm = 10, "
    "1 inch = 25.4). Never guess."
)


def check_edit(text, reply):
    lower = text.lower()
    if reply.get("op") != "edit":
        raise ValueError("I can change a plate's length, width, thickness, hole "
                         "diameter or edge distance.")
    if re.search(r"\b(longer|shorter|thicker|thinner|wider|narrower|bigger|smaller|"
                 r"more|less|by|double|twice|half|halve)\b", lower):
        raise ValueError("Give the new size, for example 'make it 140 mm long'.")
    if re.search(r"\bm\d+\b", lower):
        raise ValueError("Give the hole diameter in mm instead of a thread size.")
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    changes = {}
    for key, name in EDIT_NAMES.items():
        value = reply.get(name)
        if value is None:
            continue
        value = validate_dimension(name[:-3], value)
        options = [value, value / 2] if key == "h" and "radius" in lower else [value]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError("State each new size with a number.")
        found.remove(match)
        changes[key] = value
    check_all_used(found)
    if not changes:
        raise ValueError("What should the new size be?")
    return "edit", changes


KEY_FIELDS = ("diameter_mm", "length_mm", "keyway_width_mm",
              "keyway_depth_mm", "keyway_length_mm")
KEY_SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["keyshaft", "unsupported"]},
        **{name: {"type": ["number", "null"]} for name in KEY_FIELDS},
    },
    "required": ["op", *KEY_FIELDS],
}
KEY_PROMPT = (
    "Extract a CAD request. op is 'keyshaft' only for one new solid shaft with "
    "one keyway at one end; anything else is 'unsupported'. length_mm is the "
    "whole shaft, keyway_length_mm is the slot. Give mm (1 cm = 10, "
    "1 inch = 25.4). If the user did not state a value, use null. Never guess."
)
KEYWAY = r"\bkey ?(way|slot)( slot)?\b"


def check_keyway(text, reply):
    lower = text.lower()
    if reply.get("op") != "keyshaft" or re.search(
            r"\bkey ?(ways|slots)\b|\b(two|both|middle|centre|center)\b", lower):
        raise ValueError("I can make one keyway at one end of a plain shaft.")
    values = [reply.get(name) for name in KEY_FIELDS]
    labels = ("shaft diameter", "shaft length", "keyway width", "keyway depth",
              "keyway length")
    for label, value in zip(labels, values):
        if value is None:
            hint = ""
            size = usual_key(values[0]) if values[0] else None
            if size and label in ("keyway width", "keyway depth"):
                hint = f" The usual size here is {size[0]:g} wide, {size[1]:g} deep."
            raise ValueError(f"What {label} do you want?{hint} Add it and try again.")
    values = validate_keyway(*values)
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for label, value in zip(labels, values):
        options = [value, value / 2] if label == "shaft diameter" and "radius" in lower else [value]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError(f"Could not find the {label} in your text. "
                             "State it with a number.")
        found.remove(match)
    check_all_used(found)
    return ("keyshaft", *values)


STEP_SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["steps", "unsupported"]},
        "sections": {"type": "array", "items": {
            "type": "object",
            "properties": {"diameter_mm": {"type": ["number", "null"]},
                           "length_mm": {"type": ["number", "null"]}},
            "required": ["diameter_mm", "length_mm"]}},
    },
    "required": ["op", "sections"],
}
STEP_PROMPT = (
    "Extract a CAD request. op is 'steps' only for one new solid stepped shaft; "
    "anything else is 'unsupported'. List each section in the order the user "
    "gives it, with its own diameter and length. Give mm (1 cm = 10, "
    "1 inch = 25.4). If the user did not state a value, use null. Never guess."
)
STEPPED = r"\b(stepped|steps?|then)\b"


def check_steps(text, reply):
    lower = text.lower()
    if reply.get("op") != "steps":
        raise ValueError("I can make a plain stepped shaft from solid sections.")
    sections = [(s.get("diameter_mm"), s.get("length_mm")) for s in reply["sections"]]
    if any(None in pair for pair in sections):
        raise ValueError("Give both a diameter and a length for every section.")
    sections = validate_steps(sections)
    lower = re.sub(rf"\b{len(sections)}\s*(?=(steps?|sections?)\b)", "", lower)
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for diameter, length in sections:
        for value, halves in ((diameter, "radius" in lower), (length, False)):
            options = [value, value / 2] if halves else [value]
            match = next((n for n in found
                          if any(abs(n - o) < 1e-6 for o in options)), None)
            if match is None:
                raise ValueError("State the diameter and length of every section "
                                 "with numbers.")
            found.remove(match)
    check_all_used(found)
    return "steps", sections


def name_diameter(text, plate_selected):
    """On a round part 'thick' means diameter. The model reads it unreliably."""
    if plate_selected or re.search(r"\bplate\b", text):
        return text
    return re.sub(r"\bthick(ness)?\b", "diameter", text)


def check_feature(kind, text, reply):
    lower = text.lower()
    if reply.get("op") != kind:
        raise ValueError(f"I can make one plain {kind} at a time. Nothing was built.")
    if kind == "chamfer" and re.search(r"\b(one|single|1) (end|side)\b", lower):
        raise ValueError("I can only chamfer both ends so far. Nothing was built.")
    fields = features.SPECS[kind][1]
    values = features.validate(kind, {k: reply.get(f) for k, (f, _) in fields.items()})
    lower = re.sub(r"\b45 ?(degrees?|deg|\u00b0)", "", lower)
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for key, value in values.items():
        if key == "b" and not value:
            continue
        halves = key in features.DIAMETER_KEYS and "radius" in lower
        options = [value, value / 2] if halves else [value]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError(f"Could not find the {fields[key][1]} in your text. "
                             "State it with a number.")
        found.remove(match)
    check_all_used(found)
    return "feature", kind, values


def ask_feature(kind, text):
    fields = [f for f, _ in features.SPECS[kind][1].values()]
    schema = {"type": "object",
              "properties": {"op": {"type": "string", "enum": [kind, "unsupported"]},
                             **{f: {"type": ["number", "null"]} for f in fields}},
              "required": ["op", *fields]}
    prompt = (f"Extract a CAD request. op is '{kind}' only for {features.SPECS[kind][2]} "
              "Anything else is 'unsupported'. Values are in mm. If the user did not "
              "state a value, use null. Never guess or calculate.")
    return check_feature(kind, text, ask_model(text, prompt, schema))


def interpret(text, plate_selected=False):
    text = normalize(text)
    kinds = features.kinds_in(text)
    if kinds:
        rest = text
        for kind in kinds:
            rest = re.sub(rf"\b({features.SPECS[kind][0]})\b", "", rest)
        if "spline" in kinds:
            rest = re.sub(r"\bteeth\b", "", rest)
        check_supported(rest)
        if len(kinds) > 1 or re.search(KEYWAY + r"|\b(stepped|plate)\b", text):
            raise ValueError("I can't combine those features in one part yet, so "
                             "nothing was built.")
        return ask_feature(kinds[0], text)
    text = name_diameter(text, plate_selected)
    if (re.search(r"\bholes?\b", text) and not plate_selected
            and not re.search(r"\bplate\b", text)):
        raise ValueError("I can't make holes in shafts yet, so nothing was built.")
    keyed = re.search(KEYWAY + r"|\bkey ?(ways|slots)\b", text.lower())
    check_supported(re.sub(KEYWAY, "", text.lower()))
    stepped = re.search(STEPPED, text.lower()) and not re.search(
        r"\bplate\b", text.lower()) and not plate_selected
    if keyed and stepped:
        raise ValueError("I can't combine a keyway with steps yet, so nothing "
                         "was built.")
    if stepped:
        return check_steps(text, ask_model(text, STEP_PROMPT, STEP_SCHEMA))
    if keyed:
        return check_keyway(text, ask_model(text, KEY_PROMPT, KEY_SCHEMA))
    new_part = re.search(r"^\s*(create|add)\b|\b(a|new)\b.*\b(plate|shaft|rod|pin)\b",
                         text.lower())
    if plate_selected and not new_part:
        return check_edit(text, ask_model(text, EDIT_PROMPT, EDIT_SCHEMA))
    if re.search(r"\bplate\b", text.lower()):
        return check_plate(text, ask_model(text, PLATE_PROMPT, PLATE_SCHEMA))
    return check_reply(text, ask_model(text))
