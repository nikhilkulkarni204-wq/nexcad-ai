"""Adds the NEXCAD AI toolbar button when FreeCAD starts."""
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

TOOLBAR_NAME = "NexcadToolbar"


def open_panel():
    from nexcad.panel import show_panel
    show_panel()


def install():
    window = Gui.getMainWindow()
    bar = window.findChild(QtWidgets.QToolBar, TOOLBAR_NAME)
    if bar is None:
        bar = window.addToolBar("NEXCAD")
        bar.setObjectName(TOOLBAR_NAME)
        bar.addAction("NEXCAD AI").triggered.connect(lambda *_: open_panel())

        def keep_visible(*_):  # FreeCAD hides toolbars when workbenches change
            QtCore.QTimer.singleShot(0, bar.show)

        window.workbenchActivated.connect(keep_visible)
    bar.show()
    QtCore.QTimer.singleShot(2000, bar.show)  # after FreeCAD restores its layout
