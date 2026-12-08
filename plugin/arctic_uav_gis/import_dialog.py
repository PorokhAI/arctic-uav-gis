"""Диалог импорта векторных данных и полигонализации растров для QGIS 4."""
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QComboBox, QLineEdit, QPushButton,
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
        self.setMinimumWidth(540)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.layer_combo = QComboBox(self)
        self.refresh_layers()
        form.addRow("Слой проекта QGIS:", self.layer_combo)

        self.table_edit = QLineEdit(self)
        self.table_edit.setPlaceholderText("Например: osm_roads")
        form.addRow("Имя таблицы staging:", self.table_edit)

        self.crs_edit = QLineEdit("EPSG:4326", self)
        form.addRow("Целевая система координат:", self.crs_edit)

        self.source_edit = QLineEdit(self)
        self.source_edit.setPlaceholderText("URL набора данных или описание источника")
        form.addRow("Источник / URL:", self.source_edit)

        self.license_edit = QLineEdit(self)
        self.license_edit.setPlaceholderText("Например: ODbL 1.0")
        form.addRow("Лицензия:", self.license_edit)

        self.band_spin = QSpinBox(self)
        self.band_spin.setRange(1, 999)
        self.band_spin.setValue(1)
        form.addRow("Канал растра:", self.band_spin)

        self.field_edit = QLineEdit("DN", self)
        form.addRow("Поле класса растра:", self.field_edit)

        self.style_combo = QComboBox(self)
        self.style_combo.addItem("Автоматически", "auto")
        self.style_combo.addItem("Уникальные значения", "categorized")
        self.style_combo.addItem("Градуированная символика", "graduated")
        self.style_combo.addItem("Без оформления", "none")
        form.addRow("Оформление слоя:", self.style_combo)

        self.style_field_edit = QLineEdit(self)
        self.style_field_edit.setPlaceholderText(
            "Необязательно; например DN, landcover, elevation"
        )
        form.addRow("Поле для символики:", self.style_field_edit)

        self.eight_check = QCheckBox(
            "Считать диагонально соприкасающиеся пиксели связанными", self
        )
        form.addRow("", self.eight_check)
        root.addLayout(form)

        self.help_label = QLabel(
            "Векторный слой будет экспортирован в staging. Для растров будет "
            "выполнена GDAL Polygonize. После импорта плагин может автоматически "
            "назначить уникальную или градуированную символику. Для ESA WorldCover "
            "распознаются коды классов и применяется тематическая палитра.", self
        )
        self.help_label.setWordWrap(True)
        root.addWidget(self.help_label)

        refresh = QPushButton("Обновить список слоёв", self)
        refresh.clicked.connect(self.refresh_layers)
        root.addWidget(refresh)

        import_vector = QPushButton("Импортировать выбранный векторный слой", self)
        import_vector.clicked.connect(self.import_vector)
        root.addWidget(import_vector)

        polygonize = QPushButton(
            "Векторизовать выбранный растр и сохранить в PostGIS", self
        )
        polygonize.clicked.connect(self.polygonize)
        root.addWidget(polygonize)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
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

    def style_values(self):
        return (
            self.style_combo.currentData(),
            self.style_field_edit.text().strip() or None,
        )

    @staticmethod
    def _style_note(layer):
        return layer.customProperty(
            "arctic_uav_gis/style_message", ""
        )

    def import_vector(self):
        try:
            layer = self.selected_layer()
            if not isinstance(layer, QgsVectorLayer):
                raise ValueError("Выбранный слой не является векторным.")
            table, source, license_text, crs = self.common_values()
            style_mode, style_field = self.style_values()
            imported, batch_id, table, count = GeodataImporter(self.db).import_vector(
                layer, table, source, license_text, crs,
                style_mode=style_mode,
                style_field=style_field,
            )
            QgsProject.instance().addMapLayer(imported)
            style_note = self._style_note(imported)
            message = (
                "Таблица: staging.{}\nПакет: {}\nОбъектов: {}".format(
                    table, batch_id, count
                )
            )
            if style_note:
                message += "\nОформление: " + style_note
            QMessageBox.information(self, "Импорт завершён", message)
            self.refresh_layers()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта", str(exc))

    def polygonize(self):
        try:
            layer = self.selected_layer()
            if not isinstance(layer, QgsRasterLayer):
                raise ValueError("Выбранный слой не является растровым.")
            table, source, license_text, crs = self.common_values()
            field_name = self.field_edit.text().strip() or "DN"
            if not field_name.replace("_", "").isalnum() or field_name[0].isdigit():
                raise ValueError("Имя поля класса должно начинаться с буквы или подчёркивания и содержать только буквы, цифры и подчёркивания.")
            if self.band_spin.value() > layer.bandCount():
                raise ValueError("Выбранный номер канала превышает число каналов растра.")
            style_mode, style_field = self.style_values()
            imported, batch_id, table, count = RasterVectorizer(self.db).polygonize(
                layer, table, self.band_spin.value(), field_name,
                self.eight_check.isChecked(), source, license_text, crs,
                style_mode=style_mode,
                style_field=style_field or field_name,
            )
            QgsProject.instance().addMapLayer(imported)
            style_note = self._style_note(imported)
            message = (
                "Таблица: staging.{}\nПакет: {}\nПолигонов: {}".format(
                    table, batch_id, count
                )
            )
            if style_note:
                message += "\nОформление: " + style_note
            QMessageBox.information(self, "Векторизация завершена", message)
            self.refresh_layers()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка векторизации", str(exc))
