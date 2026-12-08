import os
from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import QDialog, QTableWidgetItem, QMessageBox, QPushButton
from qgis.core import QgsVectorLayer, QgsProject, QgsFeature, QgsGeometry, QgsField
from qgis.PyQt.QtCore import QVariant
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
        self.queryCombo.addItems(QUERIES.keys())
        self.connectButton.clicked.connect(self.check_connection)
        self.runButton.clicked.connect(self.run_query)
        self.importButton = QPushButton("Импорт геоданных / векторизация")
        self.importButton.setEnabled(False)
        self.importButton.clicked.connect(self.open_import_dialog)
        self.layout().insertWidget(2, self.importButton)
        self.statusLabel.setText("Не подключено")

    def check_connection(self):
        try:
            self.db = DatabaseClient(self.hostEdit.text().strip(), self.portEdit.text().strip(),
                self.databaseEdit.text().strip(), self.userEdit.text().strip(), self.passwordEdit.text())
            version = self.db.test_connection()
            self.statusLabel.setText("Подключено: " + version.split(",")[0])
            self.importButton.setEnabled(True)
        except Exception as exc:
            self.db = None
            self.importButton.setEnabled(False)
            QMessageBox.critical(self, "Ошибка подключения", str(exc))

    def open_import_dialog(self):
        if not self.db:
            QMessageBox.warning(self, "Нет подключения", "Сначала проверьте подключение к PostGIS.")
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
                params = {"lon": 40.5167, "lat": 64.5333, "radius": self.radiusSpin.value()}
            elif name == "Буфер маршрута":
                params = {"radius": self.radiusSpin.value()}
            self.last_columns, self.last_rows = self.db.fetch(QUERIES[name], params)
            visible = [c for c in self.last_columns if c != "geometry_wkt"]
            self.resultsTable.clear()
            self.resultsTable.setColumnCount(len(visible))
            self.resultsTable.setHorizontalHeaderLabels(visible)
            self.resultsTable.setRowCount(len(self.last_rows))
            for ri, row in enumerate(self.last_rows):
                values = dict(zip(self.last_columns, row))
                for ci, col in enumerate(visible):
                    self.resultsTable.setItem(ri, ci, QTableWidgetItem(str(values.get(col, ""))))
            self.resultsTable.resizeColumnsToContents()
            self.statusLabel.setText("Записей: {}".format(len(self.last_rows)))
            self._add_geometry_layer(name, visible)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка запроса", str(exc))

    def _add_geometry_layer(self, title, visible_columns):
        if "geometry_wkt" not in self.last_columns:
            return
        layer = QgsVectorLayer("Geometry?crs=EPSG:4326", title, "memory")
        provider = layer.dataProvider()
        attrs = [c for c in visible_columns]
        provider.addAttributes([QgsField(c, QVariant.String) for c in attrs])
        layer.updateFields()
        geom_index = self.last_columns.index("geometry_wkt")
        for row in self.last_rows:
            wkt = row[geom_index]
            if not wkt:
                continue
            feature = QgsFeature(layer.fields())
            try:
                feature.setGeometry(QgsGeometry.fromWkt(str(wkt)))
            except Exception:
                continue
            feature.setAttributes([str(dict(zip(self.last_columns,row)).get(c,"")) for c in attrs])
            provider.addFeature(feature)
        layer.updateExtents()
        if layer.featureCount():
            QgsProject.instance().addMapLayer(layer)
            self.iface.mapCanvas().setExtent(layer.extent())
            self.iface.mapCanvas().refresh()
