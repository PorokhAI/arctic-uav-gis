"""Основной диалог анализа Arctic UAV GIS."""
import os
from urllib.parse import unquote

from qgis.PyQt import uic
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtWidgets import (
    QDialog, QTableWidgetItem, QMessageBox, QPushButton, QLabel,
    QAbstractItemView
)
from qgis.core import (
    QgsVectorLayer, QgsRasterLayer, QgsProject, QgsFeature, QgsGeometry,
    QgsField, QgsWkbTypes, QgsCoordinateTransform,
    QgsCoordinateReferenceSystem
)

from .database import DatabaseClient
from .analysis import QUERIES
from .import_dialog import ImportDialog
from .flight_import_dialog import FlightImportDialog
from .restriction_zone_import_dialog import RestrictionZoneImportDialog


FORM_CLASS, _ = uic.loadUiType(os.path.join(os.path.dirname(__file__), "dialog.ui"))


class ArcticUavGisDialog(QDialog, FORM_CLASS):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.setupUi(self)
        self.iface = iface
        self.db = None
        self.import_dialog = None
        self.flight_import_dialog = None
        self.last_columns, self.last_rows = [], []
        self.queryCombo.addItems(list(QUERIES.keys()))
        self.connectButton.clicked.connect(self.check_connection)
        self.runButton.clicked.connect(self.run_query)

        self.importButton = QPushButton("Импорт геоданных / векторизация", self)
        self.importButton.setEnabled(False)
        self.importButton.clicked.connect(self.open_import_dialog)
        self.layout().insertWidget(2, self.importButton)

        self.flightImportButton = QPushButton("Импорт телеметрии БПЛА", self)
        self.flightImportButton.setEnabled(False)
        self.flightImportButton.clicked.connect(self.open_flight_import_dialog)
        self.layout().insertWidget(3, self.flightImportButton)

        self.restrictionZoneImportButton = QPushButton("Импорт зон ограничений из файла", self)
        self.restrictionZoneImportButton.setEnabled(False)
        self.restrictionZoneImportButton.clicked.connect(self.open_restriction_zone_import_dialog)
        self.layout().insertWidget(4, self.restrictionZoneImportButton)

        # Делаем таблицу результатов заметной и удобной для просмотра.
        self.resultsLabel = QLabel("Результаты запроса", self)
        self.layout().insertWidget(
            self.layout().indexOf(self.resultsTable),
            self.resultsLabel
        )
        self.resultsTable.setMinimumHeight(220)
        self.resultsTable.setAlternatingRowColors(True)
        self.resultsTable.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.resultsTable.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.setMinimumSize(780, 620)
        self.resize(900, 700)

        self.statusLabel.setText("Не подключено")
        self._ensure_openstreetmap_layer()

    def _ensure_openstreetmap_layer(self):
        """Переиспользует OSM XYZ-слой проекта и не создаёт его дубликаты."""
        project = QgsProject.instance()
        tile_url = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        marker_key = "arctic_uav_gis/openstreetmap_basemap"

        def is_our_osm_layer(layer):
            if layer.providerType().lower() != "wms":
                return False

            # Метка распознаёт слои, созданные актуальными версиями плагина.
            if layer.customProperty(marker_key, False):
                return True

            # QGIS может сохранять URL XYZ в percent-encoded виде,
            # поэтому сравниваем декодированный источник без учёта регистра.
            source = unquote(layer.source()).lower()
            normalized_tile_url = unquote(tile_url).lower()
            return (
                "tile.openstreetmap.org" in source
                and normalized_tile_url in source
            )

        for existing_layer in project.mapLayers().values():
            if is_our_osm_layer(existing_layer):
                if not existing_layer.isValid():
                    continue

                # Помечаем ранее добавленный слой, чтобы последующие
                # открытия диалога распознавали его независимо от URI.
                existing_layer.setCustomProperty(marker_key, True)
                return True

        uri = (
            "type=xyz"
            f"&url={tile_url}"
            "&zmin=0"
            "&zmax=19"
        )
        osm_layer = QgsRasterLayer(uri, "OpenStreetMap", "wms")

        if not osm_layer.isValid():
            return False

        osm_layer.setCustomProperty(marker_key, True)

        # Добавляем подложку в конец дерева слоёв, чтобы векторные слои
        # с результатами анализа отображались поверх неё.
        project.addMapLayer(osm_layer, False)
        layer_tree = project.layerTreeRoot()
        layer_node = layer_tree.addLayer(osm_layer)
        layer_node.setItemVisibilityChecked(True)

        return True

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
            self.flightImportButton.setEnabled(True)
            self.restrictionZoneImportButton.setEnabled(True)
        except Exception as exc:
            self.db = None
            self.importButton.setEnabled(False)
            self.flightImportButton.setEnabled(False)
            self.restrictionZoneImportButton.setEnabled(False)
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

    def open_restriction_zone_import_dialog(self):
        if not self.db:
            QMessageBox.warning(
                self, "Нет подключения",
                "Сначала проверьте подключение к PostGIS."
            )
            return
        self.restriction_zone_import_dialog = RestrictionZoneImportDialog(self.db, self)
        self.restriction_zone_import_dialog.exec()

    def open_flight_import_dialog(self):
        if not self.db:
            QMessageBox.warning(
                self, "Нет подключения",
                "Сначала проверьте подключение к PostGIS."
            )
            return
        self.flight_import_dialog = FlightImportDialog(self.db, self)
        self.flight_import_dialog.exec()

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

        geometry_index = self.last_columns.index("geometry_wkt")
        parsed_features = []
        skipped_count = 0

        def collect_geometry_parts(geometry):
            """Разделяет GeometryCollection на поддерживаемые типы геометрии."""
            if geometry.isNull() or geometry.isEmpty():
                return []

            flat_type = QgsWkbTypes.flatType(geometry.wkbType())
            if flat_type == QgsWkbTypes.GeometryCollection:
                parts = []
                for child in geometry.asGeometryCollection():
                    parts.extend(collect_geometry_parts(child))
                return parts

            family = QgsWkbTypes.geometryType(geometry.wkbType())
            if family in (
                QgsWkbTypes.PointGeometry,
                QgsWkbTypes.LineGeometry,
                QgsWkbTypes.PolygonGeometry
            ):
                return [(geometry, family)]

            return []

        for row in self.last_rows:
            wkt = row[geometry_index]
            if not wkt:
                continue

            geometry = QgsGeometry.fromWkt(str(wkt))
            if geometry.isNull() or geometry.isEmpty():
                skipped_count += 1
                continue

            values = dict(zip(self.last_columns, row))
            parts = collect_geometry_parts(geometry)

            if not parts:
                skipped_count += 1
                continue

            for part, family in parts:
                parsed_features.append((part, values, family))

        if not parsed_features:
            self.statusLabel.setText(
                "Запрос выполнен, но поддерживаемые геометрические объекты не найдены."
            )
            return

        family_config = {
            QgsWkbTypes.PointGeometry: ("MultiPoint", "Точки"),
            QgsWkbTypes.LineGeometry: ("MultiLineString", "Линии"),
            QgsWkbTypes.PolygonGeometry: ("MultiPolygon", "Полигоны")
        }
        present_families = {
            family for _, _, family in parsed_features
        }

        total_added = 0
        created_layers = 0
        combined_extent = None

        for family, (memory_type, family_label) in family_config.items():
            family_features = [
                (geometry, values)
                for geometry, values, item_family in parsed_features
                if item_family == family
            ]
            if not family_features:
                continue

            layer_name = title
            if len(present_families) > 1:
                layer_name = f"{title} — {family_label.lower()}"

            layer = QgsVectorLayer(
                f"{memory_type}?crs=EPSG:4326",
                layer_name,
                "memory"
            )
            if not layer.isValid():
                skipped_count += len(family_features)
                continue

            provider = layer.dataProvider()
            provider.addAttributes([
                QgsField(column, QMetaType.Type.QString)
                for column in visible_columns
            ])
            layer.updateFields()

            features = []
            for geometry, values in family_features:
                geometry.convertToMultiType()

                feature = QgsFeature(layer.fields())
                feature.setGeometry(geometry)
                feature.setAttributes([
                    "" if values.get(column) is None else str(values.get(column))
                    for column in visible_columns
                ])
                features.append(feature)

            provider.addFeatures(features)
            layer.updateExtents()

            if layer.featureCount() == 0:
                continue

            QgsProject.instance().addMapLayer(layer)
            total_added += layer.featureCount()
            created_layers += 1

            if combined_extent is None:
                combined_extent = layer.extent()
            else:
                combined_extent.combineExtentWith(layer.extent())

        if created_layers:
            canvas = self.iface.mapCanvas()
            if combined_extent is not None:
                # Геометрии результирующих слоёв создаются в EPSG:4326,
                # а холст отображает карту в CRS проекта. Преобразуем
                # extent в CRS холста перед масштабированием.
                project = QgsProject.instance()
                source_crs = QgsCoordinateReferenceSystem("EPSG:4326")
                destination_crs = canvas.mapSettings().destinationCrs()

                canvas_extent = combined_extent
                if destination_crs.isValid() and source_crs != destination_crs:
                    transform = QgsCoordinateTransform(
                        source_crs, destination_crs, project
                    )
                    canvas_extent = transform.transformBoundingBox(
                        combined_extent
                    )

                canvas_extent.scale(1.15)
                canvas.setExtent(canvas_extent)
            canvas.refresh()

            message = (
                f"Добавлено объектов: {total_added}; "
                f"создано слоёв: {created_layers}"
            )
            if skipped_count:
                message += f"; пропущено объектов: {skipped_count}"
            self.statusLabel.setText(message)
        else:
            self.statusLabel.setText(
                "Запрос выполнен, но создать слои с геометрией не удалось."
            )
