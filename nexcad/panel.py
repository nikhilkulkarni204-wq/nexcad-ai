"""Command panel docked inside FreeCAD."""
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from .commands import USAGE, parse_command
from .executor import create_shaft

PANEL_NAME = "NexcadPanel"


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

        button.clicked.connect(self.run_command)
        self.entry.returnPressed.connect(self.run_command)

    def run_command(self):
        try:
            diameter, length = parse_command(self.entry.text())
            shaft = create_shaft(diameter, length)
        except Exception as error:  # show every failure to the user
            self.message.setText(f"Not created: {error}")
            return
        self.message.setText(
            f"Created {shaft.Label}: diameter {diameter:g} mm, length {length:g} mm")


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
