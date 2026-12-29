"""Plain English -> checked shaft command, using a local Ollama model."""
import json
import re
import urllib.request

from .commands import validate_shaft

MODEL = "qwen3.5:4b"
URL = "http://localhost:11434/api/chat"
SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": ["shaft", "unsupported"]},
        "diameter_mm": {"type": ["number", "null"]},
        "length_mm": {"type": ["number", "null"]},
    },
    "required": ["op", "diameter_mm", "length_mm"],
}
PROMPT = (
    "Extract a CAD request. op is 'shaft' only for one new plain solid cylinder, "
    "shaft, rod or pin. Holes, hollow parts, steps, threads, edits and other "
    "shapes are 'unsupported'. Give values in mm (1 cm = 10, 1 inch = 25.4). "
    "diameter is twice the radius. If the user did not state a value, use null. "
    "Never guess."
)
FACTORS = {"": 1, "mm": 1, "cm": 10, "m": 1000, "inch": 25.4, "inches": 25.4, '"': 25.4}


def ask_model(text):
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": text}],
        "format": SCHEMA,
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
    if reply.get("op") != "shaft":
        raise ValueError("Only a plain solid shaft is supported so far.")
    values = [reply.get("diameter_mm"), reply.get("length_mm")]
    for name, value in zip(("diameter", "length"), values):
        if value is None:
            raise ValueError(f"What {name} do you want? Add it and try again.")
    diameter, length = validate_shaft(*values)

    lower = text.lower()
    found = [float(n) * FACTORS[u] for n, u in re.findall(
        r'(\d+(?:\.\d+)?)\s*(?:(mm|cm|m|inches|inch|")(?![a-z]))?', lower)]
    for name, value in (("diameter", diameter), ("length", length)):
        options = [value]
        if name == "diameter" and "radius" in lower:
            options = [value / 2]
        match = next((n for n in found if any(abs(n - o) < 1e-6 for o in options)), None)
        if match is None:
            raise ValueError(f"Could not find the {name} in your text. "
                             "State both diameter and length with numbers.")
        found.remove(match)  # one typed number cannot be used twice
    return diameter, length


def interpret(text):
    return check_reply(text, ask_model(text))
