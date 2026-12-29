"""FreeCAD operations."""
import FreeCAD as App

from .commands import validate_shaft


def create_shaft(diameter, length):
    """Create an editable cylindrical shaft along the Z axis (mm)."""
    diameter, length = validate_shaft(diameter, length)  # before touching the model
    doc = App.ActiveDocument or App.newDocument("NexcadPart")
    doc.openTransaction("Create shaft")  # makes it one Undo step
    try:
        shaft = doc.addObject("Part::Cylinder", "Shaft")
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
