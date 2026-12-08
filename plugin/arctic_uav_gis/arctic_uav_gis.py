"""Точка входа плагина Arctic UAV GIS для QGIS 4."""
from qgis.PyQt.QtGui import QAction
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import Qgis
from .dialog import ArcticUavGisDialog


class ArcticUavGisPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def initGui(self):
        self.action = QAction("Arctic UAV GIS", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu("&Arctic UAV GIS", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu("&Arctic UAV GIS", self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None
        if self.dialog is not None:
            self.dialog.close()
            self.dialog = None

    def run(self):
        # Не запускаем неподдерживаемую сборку при ручном копировании плагина.
        if Qgis.QGIS_VERSION_INT < 40200:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "Неподдерживаемая версия QGIS",
                "Arctic UAV GIS рассчитан на QGIS 4.2.0 и новее."
            )
            return
        if self.dialog is None:
            self.dialog = ArcticUavGisDialog(self.iface, self.iface.mainWindow())
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
