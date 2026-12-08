"""Основной диалог анализа Arctic UAV GIS."""
import os

from qgis.PyQt import uic
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtWidgets import QDialog, QTableWidgetItem, QMessageBox, QPushButton
from qgis.core import (
    QgsVectorLayer, QgsProject, QgsFeature, QgsGeometry, QgsField
)

from .database import DatabaseClient
from .analysis import QUERIES
from .import_dialog import ImportDialog


FORM_CLASS, _ = uic.loadUiType(os.path.join(os.path.dirname(__file__), "dialog.ui"))


class ArcticUavGisDialog(QDialog, FORM_CLASS):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.iface = iface
        self.db = None
        self.import_dialog = None
        self.last_columns, self.last_rows = [], []
        self.queryCombo.addItems(list(QUERIES.keys()))
        self.connectButton.clicked.connect(self.check_connection)
        self.runButton.clicked.connect(self.run_query)

        self.importButton = QPushButton("Импорт геоданных / векторизация", self)
        self.importButton.setEnabled(False)
        self.importButton.clicked.connect(self.open_import_dialog)
        self.layout().insertWidget(2, self.importButton)
        self.statusLabel.setText("Не подключено")

    def check_connection(self):
        try:
            self.db = DatabaseClient(
                self.hostEdit.text().strip(),
                self.portEdit.text().strip(),
                self.databaseEdit.text().strip(),
                self.userEdit.text().strip(),
                self.passwordEdit.text()
            )
            version = self.db.test_connection()
            self.statusLabel.setText("Подключено: " + version.split(",")[0])
            self.importButton.setEnabled(True)
        except Exception as exc:
            self.db = None
            self.importButton.setEnabled(False)
            QMessageBox.critical(self, "Ошибка подключения", str(exc))

    def open_import_dialog(self):
        if not self.db:
            QMessageBox.warning(
                self, "Нет подключения",
                "Сначала проверьте подключение к PostGIS."
            )
            return
        self.import_dialog = ImportDialog(self.db, self.iface, self)
        self.import_dialog.exec()

    def run_query(self):
        if not self.db:
            QMessageBox.warning(self, "Нет подключения", "Сначала проверьте подключение.")
            return
        try:
            name = self.queryCombo.currentText()
            params = {}
            if name == "Поиск в радиусе от станции":
                params = {
                    "lon": 40.5167,
                    "lat": 64.5333,
                    "radius": self.radiusSpin.value()
                }
            elif name == "Буфер маршрута":
                params = {"radius": self.radiusSpin.value()}

            self.last_columns, self.last_rows = self.db.fetch(QUERIES[name], params)
            visible = [column for column in self.last_columns if column != "geometry_wkt"]
            self.resultsTable.clear()
            self.resultsTable.setColumnCount(len(visible))
            self.resultsTable.setHorizontalHeaderLabels(visible)
            self.resultsTable.setRowCount(len(self.last_rows))

            for row_index, row in enumerate(self.last_rows):
                values = dict(zip(self.last_columns, row))
                for column_index, column in enumerate(visible):
                    value = values.get(column)
                    self.resultsTable.setItem(
                        row_index, column_index,
                        QTableWidgetItem("" if value is None else str(value))
                    )

            self.resultsTable.resizeColumnsToContents()
            self.statusLabel.setText("Записей: {}".format(len(self.last_rows)))
            self._add_geometry_layer(name, visible)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка запроса", str(exc))

    def _add_geometry_layer(self, title, visible_columns):
        if "geometry_wkt" not in self.last_columns:
            return

        layer = QgsVectorLayer("Geometry?crs=EPSG:4326", title, "memory")
        if not layer.isValid():
            self.statusLabel.setText("Результат запроса получен, но слой геометрии создать не удалось.")
            return

        provider = layer.dataProvider()
        provider.addAttributes([
            QgsField(column, QMetaType.Type.QString)
            for column in visible_columns
        ])
        layer.updateFields()
        geometry_index = self.last_columns.index("geometry_wkt")

        for row in self.last_rows:
            wkt = row[geometry_index]
            if not wkt:
                continue
            feature = QgsFeature(layer.fields())
            geometry = QgsGeometry.fromWkt(str(wkt))
            if geometry.isNull() or geometry.isEmpty():
                continue
            feature.setGeometry(geometry)
            values = dict(zip(self.last_columns, row))
            feature.setAttributes([
                "" if values.get(column) is None else str(values.get(column))
                for column in visible_columns
            ])
            provider.addFeature(feature)

        layer.updateExtents()
        if layer.featureCount():
            QgsProject.instance().addMapLayer(layer)
            self.iface.mapCanvas().setExtent(layer.extent())
            self.iface.mapCanvas().refresh()
