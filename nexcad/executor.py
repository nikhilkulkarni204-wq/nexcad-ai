"""FreeCAD operations."""
import math

import FreeCAD as App

from .commands import (validate_dimension, validate_keyway, validate_plate,
                       validate_shaft, validate_steps)


GAP_MM = 10


def free_x(doc):
    """X position just right of every existing part (None if there are none)."""
    right = [o.Shape.BoundBox.XMax for o in doc.Objects
             if o.isDerivedFrom("Part::Feature") and not o.Shape.isNull()]
    return max(right) + GAP_MM if right else None


def create_shaft(diameter, length):
    """Create an editable cylindrical shaft along the Z axis (mm)."""
    diameter, length = validate_shaft(diameter, length)  # before touching the model
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction("Create shaft")  # makes it one Undo step
    try:
        start = free_x(doc)
        shaft = doc.addObject("Part::Cylinder", "Shaft")
        if start is not None:
            shaft.Placement.Base.x = start + diameter / 2
        shaft.Radius = diameter / 2
        shaft.Height = length
        doc.recompute()
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()

    if App.GuiUp:
        import FreeCADGui as Gui
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    return shaft


def modify_shaft(shaft, diameter=None, length=None):
    """Change an existing cylinder as one Undo step."""
    if shaft.TypeId != "Part::Cylinder":
        raise ValueError(f"{shaft.Label} is not a shaft")
    if diameter is not None:
        diameter = validate_dimension("diameter", diameter)
    if length is not None:
        length = validate_dimension("length", length)
    doc = shaft.Document
    doc.openTransaction("Modify shaft")
    try:
        if diameter is not None:
            shaft.Radius = diameter / 2
        if length is not None:
            shaft.Height = length
        doc.recompute()
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()


def export_part(part, path):
    """Write a part to a .step or .stl file."""
    if path.lower().endswith((".step", ".stp")):
        part.Shape.exportStep(path)
    elif path.lower().endswith(".stl"):
        import MeshPart
        mesh = MeshPart.meshFromShape(
            Shape=part.Shape, LinearDeflection=0.05, AngularDeflection=0.1)
        mesh.write(path)
    else:
        raise ValueError("File name must end in .step or .stl")


def create_plate(length, width, thickness, hole, edge):
    """Plate with four through holes. Holes follow later edits to the plate."""
    length, width, thickness, hole, edge = validate_plate(
        length, width, thickness, hole, edge)
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction("Create plate")
    try:
        start = free_x(doc) or 0
        base = doc.addObject("Part::Box", "PlateBlank")
        base.Placement.Base.x = start
        base.Length, base.Width, base.Height = length, width, thickness
        near = f"{edge} mm"
        near_x = f"{base.Name}.Placement.Base.x + {edge} mm"
        far_x = f"{base.Name}.Placement.Base.x + {base.Name}.Length - {edge} mm"
        far_y = f"{base.Name}.Width - {edge} mm"
        holes = []
        for x, y in ((near_x, near), (far_x, near), (near_x, far_y), (far_x, far_y)):
            pin = doc.addObject("Part::Cylinder", "Hole")
            pin.Radius = hole / 2
            pin.setExpression("Height", f"{base.Name}.Height + 2 mm")
            pin.setExpression(".Placement.Base.x", x)
            pin.setExpression(".Placement.Base.y", y)
            pin.Placement.Base.z = -1  # overshoot so the cut goes right through
            if holes:  # editing the first hole's Radius changes all four
                pin.setExpression("Radius", f"{holes[0].Name}.Radius")
            holes.append(pin)
        tool = doc.addObject("Part::Compound", "Holes")
        tool.Links = holes
        plate = doc.addObject("Part::Cut", "MountingPlate")
        plate.Base, plate.Tool = base, tool
        doc.recompute()
        expected = (length * width - 4 * math.pi * (hole / 2) ** 2) * thickness
        if not plate.Shape.isValid() or abs(plate.Shape.Volume - expected) > 0.01:
            raise RuntimeError("The plate geometry failed its volume check")
    except Exception:
        doc.abortTransaction()
        doc.recompute()
        raise
    doc.commitTransaction()

    if App.GuiUp:
        import FreeCADGui as Gui
        for part in [base, tool] + holes:
            part.ViewObject.Visibility = False
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    return plate


def is_plate(part):
    return (part.TypeId == "Part::Cut" and part.Base.TypeId == "Part::Box"
            and part.Tool.TypeId == "Part::Compound" and len(part.Tool.Links) == 4)


def plate_values(plate):
    """Current sizes, read from the model (so manual edits are respected)."""
    base, first = plate.Base, plate.Tool.Links[0]
    return {"l": base.Length.Value, "w": base.Width.Value, "t": base.Height.Value,
            "h": 2 * first.Radius.Value,
            "e": first.Placement.Base.x - base.Placement.Base.x}


def modify_plate(plate, changes):
    """Change any of l, w, t, h, e on an existing plate as one Undo step."""
    if not is_plate(plate):
        raise ValueError(f"{plate.Label} is not a NEXCAD plate")
    if set(changes) - set("lwthe"):
        raise ValueError("A plate has l, w, t, h and e. It has no diameter d.")
    new = {**plate_values(plate), **changes}
    length, width, thickness, hole, edge = validate_plate(*(new[k] for k in "lwthe"))
    doc, base, holes = plate.Document, plate.Base, plate.Tool.Links
    name = base.Name
    near_x = f"{name}.Placement.Base.x + {edge} mm"
    far_x = f"{name}.Placement.Base.x + {name}.Length - {edge} mm"
    near_y, far_y = f"{edge} mm", f"{name}.Width - {edge} mm"
    doc.openTransaction("Modify plate")
    try:
        base.Length, base.Width, base.Height = length, width, thickness
        holes[0].Radius = hole / 2  # the other three follow it
        spots = ((near_x, near_y), (far_x, near_y), (near_x, far_y), (far_x, far_y))
        for pin, (x, y) in zip(holes, spots):
            pin.setExpression(".Placement.Base.x", x)
            pin.setExpression(".Placement.Base.y", y)
        doc.recompute()
        expected = (length * width - math.pi * hole ** 2) * thickness
        if not plate.Shape.isValid() or abs(plate.Shape.Volume - expected) > 0.01:
            raise RuntimeError("The changed plate failed its volume check")
    except Exception:
        doc.abortTransaction()
        doc.recompute()
        raise
    doc.commitTransaction()
    return plate_values(plate)


def create_keyed_shaft(diameter, length, width, depth, key_length):
    """Shaft along Z with one keyway open at the top end."""
    diameter, length, width, depth, key_length = validate_keyway(
        diameter, length, width, depth, key_length)
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction("Create keyed shaft")
    try:
        start = free_x(doc)
        blank = doc.addObject("Part::Cylinder", "ShaftBlank")
        blank.Radius, blank.Height = diameter / 2, length
        if start is not None:
            blank.Placement.Base.x = start + diameter / 2
        floor = f"{blank.Name}.Placement.Base.x + {blank.Name}.Radius - {depth} mm"
        inner = f"{blank.Name}.Height - {key_length - width / 2} mm"

        slot = doc.addObject("Part::Box", "KeySlot")
        slot.Length, slot.Width = depth + 1, width
        slot.Height = key_length - width / 2 + 1  # overshoot the shaft end
        slot.Placement.Base.y = -width / 2
        slot.setExpression(".Placement.Base.x", floor)
        slot.setExpression(".Placement.Base.z", inner)

        nose = doc.addObject("Part::Cylinder", "KeyRound")
        nose.Radius, nose.Height = width / 2, depth + 1
        nose.Placement.Rotation = App.Rotation(App.Vector(0, 1, 0), 90)
        nose.setExpression(".Placement.Base.x", floor)
        nose.setExpression(".Placement.Base.z", inner)

        tool = doc.addObject("Part::Fuse", "KeywayTool")
        tool.Base, tool.Tool = slot, nose
        shaft = doc.addObject("Part::Cut", "KeyedShaft")
        shaft.Base, shaft.Tool = blank, tool
        doc.recompute()
        full = math.pi * (diameter / 2) ** 2 * length
        if (not shaft.Shape.isValid() or len(shaft.Shape.Solids) != 1
                or not 0 < shaft.Shape.Volume < full):
            raise RuntimeError("The keyway geometry failed its check")
    except Exception:
        doc.abortTransaction()
        doc.recompute()
        raise
    doc.commitTransaction()

    if App.GuiUp:
        import FreeCADGui as Gui
        for part in (blank, slot, nose, tool):
            part.ViewObject.Visibility = False
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    return shaft


def create_stepped_shaft(sections):
    """Coaxial cylinders stacked along Z. Upper sections follow length edits."""
    sections = validate_steps(sections)
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction("Create stepped shaft")
    try:
        start = free_x(doc)
        widest = max(d for d, _ in sections)
        x = 0 if start is None else start + widest / 2
        parts = []
        for diameter, length in sections:
            part = doc.addObject("Part::Cylinder", "Section")
            part.Radius, part.Height = diameter / 2, length
            part.Placement.Base.x = x
            if parts:
                below = parts[-1].Name
                part.setExpression(".Placement.Base.z",
                                   f"{below}.Placement.Base.z + {below}.Height")
            parts.append(part)
        shaft = doc.addObject("Part::MultiFuse", "SteppedShaft")
        shaft.Shapes = parts
        shaft.Refine = True
        doc.recompute()
        expected = sum(math.pi * (d / 2) ** 2 * l for d, l in sections)
        if (not shaft.Shape.isValid() or len(shaft.Shape.Solids) != 1
                or abs(shaft.Shape.Volume - expected) > 0.01):
            raise RuntimeError("The stepped shaft failed its volume check")
    except Exception:
        doc.abortTransaction()
        doc.recompute()
        raise
    doc.commitTransaction()

    if App.GuiUp:
        import FreeCADGui as Gui
        for part in parts:
            part.ViewObject.Visibility = False
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    return shaft
