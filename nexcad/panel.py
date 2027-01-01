"""Command panel docked inside FreeCAD."""
import re
from concurrent.futures import ThreadPoolExecutor

import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from . import features
from .commands import (USAGE, key_note, parse_command, parse_keyway, parse_plate,
                       parse_set, parse_steps, plate_warning)
from .executor import (create_keyed_shaft, create_plate, create_shaft, create_stepped_shaft,
                       export_part, is_plate,
                       modify_plate, modify_shaft)
from .interpreter import interpret

PANEL_NAME = "NexcadPanel"
WORKER = ThreadPoolExecutor(max_workers=1)  # keeps FreeCAD responsive


def selected_part():
    selection = Gui.Selection.getSelection()
    if len(selection) != 1 or not hasattr(selection[0], "Shape"):
        raise ValueError("Select exactly one part in the model tree first.")
    return selection[0]


class CommandPanel(QtWidgets.QDockWidget):
    def __init__(self, parent=None):
        super().__init__("NEXCAD AI", parent)
        self.setObjectName(PANEL_NAME)

        body = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(body)
        self.entry = QtWidgets.QLineEdit()
        self.entry.setPlaceholderText("shaft d=20 l=100")
        button = QtWidgets.QPushButton("Run")
        self.message = QtWidgets.QLabel(USAGE)
        self.message.setWordWrap(True)
        step = QtWidgets.QPushButton("Export STEP")
        stl = QtWidgets.QPushButton("Export STL")
        step.clicked.connect(lambda: self.export("step"))
        stl.clicked.connect(lambda: self.export("stl"))
        for widget in (self.entry, button, self.message, step, stl):
            layout.addWidget(widget)
        layout.addStretch()
        self.setWidget(body)

        self.job = None
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.check_ai)

        button.clicked.connect(self.run_command)
        self.entry.returnPressed.connect(self.run_command)

    def run_command(self):
        text = self.entry.text().strip()
        if self.job:
            return
        first = text.lower().split(" ")[0]
        direct = (first in ("shaft", "set", "plate", *features.SPECS) and "=" in text
                  or re.fullmatch(r"steps( +[\d.]+x[\d.]+)+", text.lower()))
        if text and not direct:
            self.message.setText("Asking the local AI...")
            chosen = Gui.Selection.getSelection()
            plate_selected = len(chosen) == 1 and is_plate(chosen[0])
            self.job = WORKER.submit(interpret, text, plate_selected)
            self.timer.start(200)
            return
        try:
            if first == "set":
                changes = parse_set(text)
                part = selected_part()
                if is_plate(part):
                    now = modify_plate(part, changes)
                    self.message.setText(
                        "Changed {}: {l:g} x {w:g} x {t:g} mm, {h:g} mm holes, centres "
                        "{e:g} mm from the edges. Ctrl+Z undoes it.".format(
                            part.Label, **now) + plate_warning(now["h"], now["e"]))
                    return
                if set(changes) - {"d", "l"}:
                    raise ValueError("A shaft only has d and l.")
                modify_shaft(part, changes.get("d"), changes.get("l"))
                self.message.setText(
                    f"Changed {part.Label}: diameter {2 * part.Radius.Value:g} mm, "
                    f"length {part.Height.Value:g} mm. Ctrl+Z undoes it.")
                return
            if first in features.SPECS:
                kind, values = features.parse(text)
                part = features.create(kind, values)
                self.message.setText(
                    f"Created {part.Label}: {features.command(kind, values)} (mm). "
                    "No strength or standards check was done.")
                return
            if first == "steps":
                sections = parse_steps(text)
                shaft = create_stepped_shaft(sections)
                self.message.setText(
                    f"Created {shaft.Label}: {len(sections)} sections, "
                    f"{sum(l for _, l in sections):g} mm long. Shoulders are sharp; "
                    "add fillets before any strength use.")
                return
            if first == "plate":
                values = parse_plate(text)
                plate = create_plate(*values)
                self.message.setText(
                    "Created {}: {:g} x {:g} x {:g} mm, four {:g} mm holes, centres "
                    "{:g} mm from the edges.".format(plate.Label, *values)
                    + plate_warning(values[3], values[4]))
                return
            if first == "shaft" and "kw=" in text.lower().replace(" ", ""):
                values = parse_keyway(text)
                shaft = create_keyed_shaft(*values)
                self.message.setText(
                    "Created {}: diameter {:g}, length {:g} mm, keyway {:g} wide x "
                    "{:g} deep x {:g} long.".format(shaft.Label, *values)
                    + key_note(values[0], values[2], values[3]))
                return
            diameter, length = parse_command(text)
            shaft = create_shaft(diameter, length)
        except Exception as error:  # show every failure to the user
            self.message.setText(f"Not done: {error}")
            return
        self.message.setText(
            f"Created {shaft.Label}: diameter {diameter:g} mm, length {length:g} mm")

    def check_ai(self):
        if not self.job.done():
            return
        self.timer.stop()
        job, self.job = self.job, None
        try:
            result = job.result()
        except Exception as error:
            self.message.setText(f"Not done: {error}")
            return
        if result[0] == "feature":
            command = features.command(*result[1:])
            note = "Sizes in mm. Check, then press Run."
        elif result[0] == "steps":
            command = "steps " + " ".join(f"{d:.10g}x{l:.10g}" for d, l in result[1])
            note = "Diameter x length, from the bottom up. Check, then press Run."
        elif result[0] == "keyshaft":
            command = "shaft d={:.10g} l={:.10g} kw={:.10g} kd={:.10g} kl={:.10g}".format(
                *result[1:])
            note = ("Depth is from the outer surface. Check, then press Run."
                    + key_note(result[1], result[3], result[4]))
        elif result[0] == "plate":
            command = "plate l={:.10g} w={:.10g} t={:.10g} h={:.10g} e={:.10g}".format(
                *result[1:])
            note = ("e is from each edge to the hole centre. Check, then press Run."
                    + plate_warning(result[4], result[5]))
        elif result[0] == "edit":
            command = "set" + "".join(f" {k}={v:.10g}" for k, v in result[1].items())
            note = "Keep the plate selected, check the command, then press Run."
        elif result[0] == "set":
            command = "set" + "".join(
                f" {key}={value:.10g}"
                for key, value in zip("dl", result[1:]) if value is not None)
            note = "Select the shaft, check the command, then press Run."
        else:
            command = "shaft d={:.10g} l={:.10g}".format(*result)
            note = "Check the command, then press Run."
        self.entry.setText(command)
        self.message.setText(f"AI understood: {command}. {note}")

    def export(self, kind):
        try:
            part = selected_part()
            if not part.ViewObject.Visibility:
                raise ValueError(f"{part.Label} is hidden. Select a visible part "
                                 "(or press Space to show it).")
            path, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, f"Export {part.Label}", QtCore.QStandardPaths.writableLocation(
                    QtCore.QStandardPaths.DesktopLocation) + f"/{part.Label}.{kind}",
                f"{kind.upper()} (*.{kind})")
            if not path:
                return
            if not path.lower().endswith("." + kind):
                path += "." + kind
            export_part(part, path)
        except Exception as error:
            self.message.setText(f"Not exported: {error}")
            return
        self.message.setText(f"Exported {part.Label} to {path}")


def show_panel():
    window = Gui.getMainWindow()
    old = window.findChild(QtWidgets.QDockWidget, PANEL_NAME)
    if old:  # replace the earlier copy
        window.removeDockWidget(old)
        old.setObjectName("")
        old.deleteLater()
    panel = CommandPanel(window)
    window.addDockWidget(QtCore.Qt.RightDockWidgetArea, panel)
    panel.show()
    return panel
