"""Splined shafts, bushes, chamfered shafts and flanges."""
import math
import re

from .commands import validate_dimension

# kind: trigger words, {key: (model field, label)}, wording for the model
SPECS = {
    "spline": (r"splines?|splined|spindles?", {
        "d": ("outer_diameter_mm", "shaft diameter"), "l": ("length_mm", "shaft length"),
        "n": ("spline_count", "number of splines"), "w": ("spline_width_mm", "spline width"),
        "t": ("spline_depth_mm", "spline depth"), "sl": ("spline_length_mm", "spline length")},
        "a shaft with straight splines on one end. Spline width may be called thickness."),
    "bush": (r"bush(es|ing)?|hollow|tubes?|sleeves?|bore", {
        "od": ("outer_diameter_mm", "outer diameter"),
        "id": ("inner_diameter_mm", "inner diameter"), "l": ("length_mm", "length")},
        "a plain hollow cylinder (bush, tube, sleeve or hollow shaft)."),
    "chamfer": (r"chamfer(s|ed)?", {
        "d": ("diameter_mm", "diameter"), "l": ("length_mm", "length"),
        "c": ("chamfer_mm", "chamfer size")},
        "a solid shaft with a 45 degree chamfer on both ends."),
    "flange": (r"flanges?|flanged", {
        "d": ("outer_diameter_mm", "flange diameter"), "t": ("thickness_mm", "thickness"),
        "n": ("hole_count", "number of holes"), "h": ("hole_diameter_mm", "hole diameter"),
        "pcd": ("pitch_circle_diameter_mm", "bolt circle diameter"),
        "b": ("bore_diameter_mm", "central bore")},
        "a flat round flange with equally spaced holes on a bolt circle (PCD) "
        "and an optional central bore."),
}
COUNT_KEYS = {"n"}
DIAMETER_KEYS = {"d", "od", "id", "h", "pcd", "b"}


def kinds_in(text):
    found = [k for k, spec in SPECS.items() if re.search(rf"\b({spec[0]})\b", text.lower())]
    if "flange" in found and "bush" in found:  # "flange with a bore"
        found.remove("bush")
    return found


def validate(kind, values):
    """values: {key: number}. Returns them checked, or raises ValueError."""
    fields = SPECS[kind][1]
    out = {}
    for key, (_, label) in fields.items():
        value = values.get(key)
        if key == "b" and not value:
            out[key] = 0.0
            continue
        if value is None:
            raise ValueError(f"What {label} do you want? Add it and try again.")
        if key in COUNT_KEYS:
            if value != int(value) or not 2 <= value <= 36:
                raise ValueError(f"The {label} must be a whole number from 2 to 36")
            out[key] = int(value)
        else:
            out[key] = validate_dimension(label, value)
    v = out
    if kind == "spline":
        core = v["d"] / 2 - v["t"]
        if core <= 0 or v["w"] / 2 >= core * math.sin(math.pi / v["n"]):
            raise ValueError("Splines this deep or wide would overlap. Reduce width or depth.")
        if v["sl"] >= v["l"]:
            raise ValueError("Spline length must be shorter than the shaft")
    elif kind == "bush" and v["id"] >= v["od"]:
        raise ValueError("Inner diameter must be smaller than outer diameter")
    elif kind == "chamfer" and (v["c"] >= v["d"] / 2 or 2 * v["c"] >= v["l"]):
        raise ValueError("The chamfer is too big for this shaft")
    elif kind == "flange":
        if v["pcd"] + v["h"] >= v["d"]:
            raise ValueError("Holes break through the outer edge")
        if v["pcd"] - v["h"] <= v["b"]:
            raise ValueError("Holes run into the centre of the flange")
        if v["pcd"] * math.sin(math.pi / v["n"]) <= v["h"]:
            raise ValueError("Holes overlap each other")
    return out


def command(kind, values):
    return kind + "".join(f" {k}={v:.10g}" for k, v in values.items())


def parse(text):
    words = re.sub(r"\s*=\s*", "=", text.strip().lower()).split()
    if not words or words[0] not in SPECS:
        raise ValueError("Unknown command")
    kind, values = words[0], {}
    for word in words[1:]:
        match = re.fullmatch(r"([a-z]+)=(\d+(?:\.\d+)?)(?:mm)?", word)
        if not match or match[1] not in SPECS[kind][1] or match[1] in values:
            raise ValueError(f"Cannot use '{word}' in a {kind} command")
        values[match[1]] = float(match[2])
    return kind, validate(kind, values)


def create(kind, values):
    """Build the part in FreeCAD as one Undo step."""
    import FreeCAD as App
    import Part
    from .executor import free_x

    v = validate(kind, values)
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction(f"Create {kind}")
    hidden = []
    try:
        start = free_x(doc)
        outer = v.get("d", v.get("od"))
        x = 0 if start is None else start + outer / 2
        z = App.Vector(0, 0, 1)

        def cylinder(name, diameter, height, px=0.0, py=0.0, pz=0.0):
            obj = doc.addObject("Part::Cylinder", name)
            obj.Radius, obj.Height = diameter / 2, height
            obj.Placement.Base = App.Vector(x + px, py, pz)
            return obj

        def cut(name, base, tool):
            obj = doc.addObject("Part::Cut", name)
            obj.Base, obj.Tool = base, tool
            hidden.extend([base, tool])
            return obj

        if kind == "bush":
            blank = cylinder("BushOuter", v["od"], v["l"])
            bore = cylinder("BushBore", v["id"], v["l"] + 2, pz=-1)
            bore.setExpression("Height", f"{blank.Name}.Height + 2 mm")
            part = cut("Bush", blank, bore)
            expected = math.pi / 4 * (v["od"] ** 2 - v["id"] ** 2) * v["l"]
        elif kind == "chamfer":
            blank = cylinder("ShaftBlank", v["d"], v["l"])
            doc.recompute()
            ends = [i for i, edge in enumerate(blank.Shape.Edges, 1)
                    if type(edge.Curve).__name__ == "Circle"]
            part = doc.addObject("Part::Chamfer", "ChamferedShaft")
            part.Base = blank
            part.Edges = [(i, v["c"], v["c"]) for i in ends]
            hidden.append(blank)
            r, c = v["d"] / 2, v["c"]
            expected = math.pi * r * r * v["l"] - 2 * math.pi * c * c * (r - c / 3)
        elif kind == "flange":
            disc = cylinder("FlangeDisc", v["d"], v["t"])
            holes = []
            for i in range(v["n"]):
                a = 2 * math.pi * i / v["n"]
                holes.append(cylinder("BoltHole", v["h"], v["t"] + 2,
                                      v["pcd"] / 2 * math.cos(a),
                                      v["pcd"] / 2 * math.sin(a), -1))
            if v["b"]:
                holes.append(cylinder("CentreBore", v["b"], v["t"] + 2, pz=-1))
            tool = doc.addObject("Part::Compound", "FlangeHoles")
            tool.Links = holes
            hidden.extend(holes)
            part = cut("Flange", disc, tool)
            expected = math.pi / 4 * v["t"] * (
                v["d"] ** 2 - v["n"] * v["h"] ** 2 - v["b"] ** 2)
        else:  # spline
            r, core = v["d"] / 2, v["d"] / 2 - v["t"]
            z0 = v["l"] - v["sl"]
            base = App.Vector(0, 0, z0)
            envelope = Part.makeCylinder(r, v["sl"], base)
            tooth = Part.makeBox(r, v["w"], v["sl"],
                                 App.Vector(0, -v["w"] / 2, z0)).common(envelope)
            pieces = [Part.makeCylinder(core, v["sl"], base)]
            for i in range(v["n"]):
                copy = tooth.copy()
                copy.rotate(App.Vector(0, 0, 0), z, i * 360 / v["n"])
                pieces.append(copy)
            shape = Part.makeCylinder(r, z0).fuse(pieces).removeSplitter()
            shape.translate(App.Vector(x, 0, 0))
            part = doc.addObject("Part::Feature", "SplinedShaft")
            part.Shape = shape

            def seg(radius):  # half cross-section of a tooth out to this radius
                h = v["w"] / 2
                return h * math.sqrt(radius ** 2 - h * h) + radius ** 2 * math.asin(h / radius)

            area = math.pi * core ** 2 + v["n"] * (seg(r) - seg(core))
            expected = math.pi * r * r * z0 + area * v["sl"]
        doc.recompute()
        if (not part.Shape.isValid() or len(part.Shape.Solids) != 1
                or abs(part.Shape.Volume - expected) > max(0.01, expected * 1e-6)):
            raise RuntimeError("The geometry failed its volume check")
    except Exception:
        doc.abortTransaction()
        doc.recompute()
        raise
    doc.commitTransaction()

    if App.GuiUp:
        import FreeCADGui as Gui
        for obj in hidden:
            obj.ViewObject.Visibility = False
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    return part
