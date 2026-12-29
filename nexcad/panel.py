"""Command panel docked inside FreeCAD."""
from concurrent.futures import ThreadPoolExecutor

import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from .commands import USAGE, parse_command
from .executor import create_shaft
from .interpreter import interpret

PANEL_NAME = "NexcadPanel"
WORKER = ThreadPoolExecutor(max_workers=1)  # keeps FreeCAD responsive


class CommandPanel(QtWidgets.QDockWidget):
    def __init__(self, parent=None):
        super().__init__("NEXCAD AI", parent)
        self.setObjectName(PANEL_NAME)

        body = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(body)
        self.entry = QtWidgets.QLineEdit()
        self.entry.setPlaceholderText("shaft d=20 l=100")
        button = QtWidgets.QPushButton("Create")
        self.message = QtWidgets.QLabel(USAGE)
        self.message.setWordWrap(True)
        for widget in (self.entry, button, self.message):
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
        if text and not (text.lower().startswith("shaft") and "=" in text):
            self.message.setText("Asking the local AI...")
            self.job = WORKER.submit(interpret, text)
            self.timer.start(200)
            return
        try:
            diameter, length = parse_command(text)
            shaft = create_shaft(diameter, length)
        except Exception as error:  # show every failure to the user
            self.message.setText(f"Not created: {error}")
            return
        self.message.setText(
            f"Created {shaft.Label}: diameter {diameter:g} mm, length {length:g} mm")

    def check_ai(self):
        if not self.job.done():
            return
        self.timer.stop()
        job, self.job = self.job, None
        try:
            diameter, length = job.result()
        except Exception as error:
            self.message.setText(f"Not created: {error}")
            return
        self.entry.setText(f"shaft d={diameter:.10g} l={length:.10g}")
        self.message.setText(
            f"AI understood: diameter {diameter:g} mm, length {length:g} mm. "
            "If correct, press Create.")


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
