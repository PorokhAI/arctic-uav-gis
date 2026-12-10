"""Импорт полигональных зон ограничений из файла в arctic.restriction_zones."""
import hashlib
import json
import os

from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QLineEdit, QPushButton,
    QLabel, QFileDialog, QMessageBox, QDialogButtonBox, QComboBox
)
from qgis.core import (
    QgsVectorLayer, QgsWkbTypes, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsProject, QgsGeometry
)


class RestrictionZoneImportDialog(QDialog):
    """Загрузка выбранного векторного файла непосредственно в предметную таблицу зон."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.layer = None
        self.setWindowTitle("Импорт зон ограничений из файла")
        self.setMinimumWidth(620)

        root = QVBoxLayout(self)
        form = QFormLayout()

        file_row = QHBoxLayout()
        self.path_edit = QLineEdit(self)
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("Выберите векторный файл…")
        browse = QPushButton("Обзор…", self)
        browse.clicked.connect(self.browse_file)
        file_row.addWidget(self.path_edit)
        file_row.addWidget(browse)
        form.addRow("Файл:", file_row)

        self.layer_label = QLabel("Слой не выбран", self)
        form.addRow("Слой:", self.layer_label)

        self.source_edit = QLineEdit(self)
        self.source_edit.setPlaceholderText("Например, aviation-authority")
        form.addRow("Источник (source_name):", self.source_edit)

        self.category_edit = QLineEdit(self)
        self.category_edit.setPlaceholderText("Например, danger_area")
        form.addRow("Категория зоны:", self.category_edit)

        self.type_combo = QComboBox(self)
        self.type_combo.addItem("Запрещённая (prohibited)", "prohibited")
        self.type_combo.addItem("Ограниченная (restricted)", "restricted")
        self.type_combo.addItem("Предупреждающая (caution)", "caution")
        form.addRow("Тип зоны:", self.type_combo)

        self.status_combo = QComboBox(self)
        self.status_combo.setEditable(True)
        for value in (
            "unknown", "permission_required", "activity_dependent",
            "notam_activation_required", "active", "inactive"
        ):
            self.status_combo.addItem(value, value)
        form.addRow("Статус ограничения:", self.status_combo)

        self.name_field = self._field_combo()
        self.id_field = self._field_combo(optional=True)
        self.description_field = self._field_combo(optional=True)
        form.addRow("Поле названия:", self.name_field)
        form.addRow("Поле ID (необязательно):", self.id_field)
        form.addRow("Поле описания (необязательно):", self.description_field)
        root.addLayout(form)

        self.info_label = QLabel(
            "Поддерживаются векторные файлы, которые открывает провайдер OGR "
            "в QGIS. Импортируются только полигональные объекты. Геометрия "
            "преобразуется в EPSG:4326; исходные атрибуты сохраняются в JSONB. "
            "Данные записываются сразу в arctic.restriction_zones.",
            self
        )
        self.info_label.setWordWrap(True)
        root.addWidget(self.info_label)

        actions = QHBoxLayout()
        self.preview_button = QPushButton("Проверить файл", self)
        self.preview_button.clicked.connect(self.preview)
        self.import_button = QPushButton("Импортировать зоны", self)
        self.import_button.setEnabled(False)
        self.import_button.clicked.connect(self.import_data)
        actions.addWidget(self.preview_button)
        actions.addWidget(self.import_button)
        root.addLayout(actions)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        close.rejected.connect(self.reject)
        root.addWidget(close)

    @staticmethod
    def _field_combo(optional=False):
        combo = QComboBox()
        if optional:
            combo.addItem("(не использовать)", None)
        return combo

    def browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл с зонами ограничений",
            os.path.expanduser("~"),
            "Векторные данные (*.gpkg *.geojson *.json *.shp *.kml *.gml *.tab *.dxf);;Все файлы (*.*)"
        )
        if not path:
            return
        layer = QgsVectorLayer(path, os.path.splitext(os.path.basename(path))[0], "ogr")
        if not layer.isValid():
            QMessageBox.critical(
                self, "Не удалось открыть файл",
                "QGIS/OGR не смог открыть выбранный файл как векторный слой."
            )
            return
        if layer.geometryType() != QgsWkbTypes.PolygonGeometry:
            QMessageBox.critical(
                self, "Неподдерживаемая геометрия",
                "Для зон ограничений нужен полигональный или мультиполигональный слой."
            )
            return

        self.layer = layer
        self.path_edit.setText(path)
        self.layer_label.setText(
            "{}; объектов: {}; CRS: {}".format(
                layer.name(), layer.featureCount(),
                layer.crs().authid() or "не определена"
            )
        )
        self._populate_fields()
        self.import_button.setEnabled(False)
        self.info_label.setText(
            "Файл открыт. Сопоставьте поля и нажмите «Проверить файл». "
            "Объекты будут записаны в arctic.restriction_zones."
        )

    def _populate_fields(self):
        fields = self.layer.fields()
        combos = (self.name_field, self.id_field, self.description_field)
        for combo in combos:
            optional = combo is not self.name_field
            combo.clear()
            if optional:
                combo.addItem("(не использовать)", None)
            for field in fields:
                combo.addItem(field.name(), field.name())

        def select_first(candidates, combo):
            names = [field.name().lower() for field in fields]
            for candidate in candidates:
                if candidate in names:
                    combo.setCurrentIndex(names.index(candidate) + (1 if combo is not self.name_field else 0))
                    return

        select_first(("name", "название", "title", "label"), self.name_field)
        select_first(("id", "fid", "objectid", "ogc_fid"), self.id_field)
        select_first(("description", "описание", "desc", "comment"), self.description_field)

    def _field_value(self, feature, field_name):
        if not field_name:
            return None
        value = feature[field_name]
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def preview(self):
        try:
            if self.layer is None or not self.layer.isValid():
                raise ValueError("Сначала выберите корректный векторный файл.")
            if not self.source_edit.text().strip():
                raise ValueError("Укажите название источника.")
            if not self.category_edit.text().strip():
                raise ValueError("Укажите категорию зоны.")
            if not self.layer.crs().isValid():
                raise ValueError("У слоя не определена система координат.")

            total = self.layer.featureCount()
            polygon_count = 0
            empty_count = 0
            for feature in self.layer.getFeatures():
                geometry = feature.geometry()
                if geometry is None or geometry.isNull() or geometry.isEmpty():
                    empty_count += 1
                    continue
                if QgsWkbTypes.geometryType(geometry.wkbType()) == QgsWkbTypes.PolygonGeometry:
                    polygon_count += 1

            if polygon_count == 0:
                raise ValueError("В файле не найдено непустых полигональных объектов.")

            self.info_label.setText(
                "Проверка пройдена. Всего объектов: {}; полигональных: {}; "
                "пустых геометрий: {}. CRS назначения: EPSG:4326. "
                "Повторные объекты с тем же source/layer/id будут пропущены.".format(
                    total, polygon_count, empty_count
                )
            )
            self.import_button.setEnabled(True)
        except Exception as exc:
            self.import_button.setEnabled(False)
            QMessageBox.critical(self, "Ошибка проверки файла", str(exc))

    def _source_id(self, feature, geometry):
        mapped = self._field_value(feature, self.id_field.currentData())
        if mapped:
            return mapped
        # Детерминированный ключ для файлов без собственного идентификатора.
        attributes = {
            field.name(): str(feature[field.name()])
            for field in self.layer.fields()
        }
        digest = hashlib.sha256(
            geometry.asWkb() + json.dumps(
                attributes, ensure_ascii=False, sort_keys=True
            ).encode("utf-8")
        ).hexdigest()
        return digest

    def import_data(self):
        if not self.import_button.isEnabled():
            self.preview()
            if not self.import_button.isEnabled():
                return

        answer = QMessageBox.question(
            self, "Подтверждение импорта",
            "Импортировать полигональные объекты в arctic.restriction_zones? "
            "Существующие объекты с совпадающим ключом источника будут пропущены.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        source_name = self.source_edit.text().strip()
        category = self.category_edit.text().strip()
        zone_type = self.type_combo.currentData()
        status = self.status_combo.currentText().strip() or "unknown"
        source_layer = self.layer.name()
        target_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        transform = QgsCoordinateTransform(
            self.layer.crs(), target_crs, QgsProject.instance()
        )

        inserted = 0
        skipped = 0
        invalid = 0
        sql = """
            INSERT INTO arctic.restriction_zones (
                name, zone_type, zone_category, restriction_status,
                description, zone_geom, source_name, source_layer,
                source_id, source_attributes
            )
            VALUES (
                %s, %s, %s, %s, %s,
                ST_Multi(ST_CollectionExtract(
                    ST_MakeValid(ST_Force2D(ST_GeomFromWKB(%s, 4326))), 3
                ))::geometry(MultiPolygon, 4326),
                %s, %s, %s, %s::jsonb
            )
            ON CONFLICT (source_name, source_layer, source_id)
            WHERE source_name IS NOT NULL
              AND source_layer IS NOT NULL
              AND source_id IS NOT NULL
            DO NOTHING
            RETURNING zone_id
        """

        try:
            with self.db.connect() as conn:
                with conn.cursor() as cursor:
                    for feature in self.layer.getFeatures():
                        geometry = feature.geometry()
                        if geometry is None or geometry.isNull() or geometry.isEmpty():
                            invalid += 1
                            continue
                        if QgsWkbTypes.geometryType(geometry.wkbType()) != QgsWkbTypes.PolygonGeometry:
                            invalid += 1
                            continue

                        geom = QgsGeometry(geometry)
                        try:
                            geom.transform(transform)
                            geom = geom.makeValid()
                            if geom.isNull() or geom.isEmpty():
                                invalid += 1
                                continue
                            if QgsWkbTypes.geometryType(geom.wkbType()) != QgsWkbTypes.PolygonGeometry:
                                invalid += 1
                                continue
                            geom.convertToMultiType()
                            if geom.isNull() or geom.isEmpty():
                                invalid += 1
                                continue
                        except Exception:
                            invalid += 1
                            continue

                        name = self._field_value(feature, self.name_field.currentData())
                        if not name:
                            name = "{} #{}".format(source_layer, feature.id())
                        description = self._field_value(
                            feature, self.description_field.currentData()
                        )
                        attributes = {
                            field.name(): (
                                None if feature[field.name()] is None
                                else str(feature[field.name()])
                            )
                            for field in self.layer.fields()
                        }
                        source_id = self._source_id(feature, geom)

                        cursor.execute(sql, (
                            name, zone_type, category, status, description,
                            bytes(geom.asWkb()), source_name, source_layer,
                            source_id,
                            json.dumps(attributes, ensure_ascii=False)
                        ))
                        if cursor.fetchone():
                            inserted += 1
                        else:
                            skipped += 1

            QMessageBox.information(
                self, "Импорт завершён",
                "Добавлено зон: {}\nПропущено как дубликаты: {}\n"
                "Пропущено некорректных геометрий: {}".format(
                    inserted, skipped, invalid
                )
            )
            self.accept()
        except Exception as exc:
            QMessageBox.critical(
                self, "Ошибка импорта",
                "Транзакция отменена. Данные не были частично сохранены.\n\n{}".format(exc)
            )
