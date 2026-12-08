"""Диалог импорта векторных данных и полигонализации растров для QGIS 4."""
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QLabel, QSpinBox, QCheckBox, QMessageBox, QDialogButtonBox
)
from qgis.core import QgsProject, QgsVectorLayer, QgsRasterLayer

from .importer import GeodataImporter
from .vectorization import RasterVectorizer


class ImportDialog(QDialog):
    def __init__(self, db, iface, parent=None):
        super().__init__(parent)
        self.db = db
        self.iface = iface
        self.setWindowTitle("Импорт геоданных в PostGIS")
        self.setMinimumWidth(500)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.layer_combo = __import__(
            "qgis.PyQt.QtWidgets", fromlist=["QComboBox"]
        ).QComboBox()
        self.refresh_layers()
        form.addRow("Слой проекта QGIS:", self.layer_combo)

        self.table_edit = QLineEdit()
        self.table_edit.setPlaceholderText("Например: osm_roads")
        form.addRow("Имя таблицы staging:", self.table_edit)

        self.crs_edit = QLineEdit("EPSG:4326")
        form.addRow("Целевая система координат:", self.crs_edit)

        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("URL набора данных или описание источника")
        form.addRow("Источник / URL:", self.source_edit)

        self.license_edit = QLineEdit()
        self.license_edit.setPlaceholderText("Например: ODbL 1.0")
        form.addRow("Лицензия:", self.license_edit)

        self.band_spin = QSpinBox()
        self.band_spin.setRange(1, 999)
        self.band_spin.setValue(1)
        form.addRow("Канал растра:", self.band_spin)

        self.field_edit = QLineEdit("DN")
        form.addRow("Поле класса:", self.field_edit)

        self.eight_check = QCheckBox(
            "Считать диагонально соприкасающиеся пиксели связанными"
        )
        form.addRow("", self.eight_check)
        root.addLayout(form)

        self.help_label = QLabel(
            "Векторный слой будет экспортирован в staging. Для растров будет "
            "выполнена GDAL Polygonize. Для классификации спутниковых снимков "
            "сначала подготовьте тематический растр."
        )
        self.help_label.setWordWrap(True)
        root.addWidget(self.help_label)

        refresh = QPushButton("Обновить список слоёв")
        refresh.clicked.connect(self.refresh_layers)
        root.addWidget(refresh)

        import_vector = QPushButton("Импортировать выбранный векторный слой")
        import_vector.clicked.connect(self.import_vector)
        root.addWidget(import_vector)

        polygonize = QPushButton(
            "Векторизовать выбранный растр и сохранить в PostGIS"
        )
        polygonize.clicked.connect(self.polygonize)
        root.addWidget(polygonize)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        root.addWidget(close)

    def refresh_layers(self):
        self.layer_combo.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, (QgsVectorLayer, QgsRasterLayer)) and layer.isValid():
                self.layer_combo.addItem(layer.name(), layer.id())

    def selected_layer(self):
        layer_id = self.layer_combo.currentData()
        layer = QgsProject.instance().mapLayer(layer_id) if layer_id else None
        if layer is None or not layer.isValid():
            raise ValueError("Выберите корректный слой из проекта QGIS.")
        return layer

    def common_values(self):
        return (
            self.table_edit.text().strip(),
            self.source_edit.text().strip(),
            self.license_edit.text().strip(),
            self.crs_edit.text().strip() or "EPSG:4326"
        )

    def import_vector(self):
        try:
            layer = self.selected_layer()
            if not isinstance(layer, QgsVectorLayer):
                raise ValueError("Выбранный слой не является векторным.")
            table, source, license_text, crs = self.common_values()
            imported, batch_id, table, count = GeodataImporter(self.db).import_vector(
                layer, table, source, license_text, crs
            )
            QgsProject.instance().addMapLayer(imported)
            QMessageBox.information(
                self, "Импорт завершён",
                "Таблица: staging.{}\nПакет: {}\nОбъектов: {}".format(
                    table, batch_id, count
                )
            )
            self.refresh_layers()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта", str(exc))

    def polygonize(self):
        try:
            layer = self.selected_layer()
            if not isinstance(layer, QgsRasterLayer):
                raise ValueError("Выбранный слой не является растровым.")
            table, source, license_text, crs = self.common_values()
            if not self.field_edit.text().strip().replace("_", "").isalnum():
                raise ValueError("Имя поля класса должно содержать только буквы, цифры и подчёркивания.")
            self.band_spin.setMaximum(max(1, layer.bandCount()))
            imported, batch_id, table, count = RasterVectorizer(self.db).polygonize(
                layer, table, self.band_spin.value(),
                self.field_edit.text().strip() or "DN",
                self.eight_check.isChecked(), source, license_text, crs
            )
            QgsProject.instance().addMapLayer(imported)
            QMessageBox.information(
                self, "Векторизация завершена",
                "Таблица: staging.{}\nПакет: {}\nПолигонов: {}".format(
                    table, batch_id, count
                )
            )
            self.refresh_layers()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка векторизации", str(exc))
