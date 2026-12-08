"""Импорт векторных слоёв QGIS 4 в PostGIS/staging."""
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsProject, QgsVectorFileWriter, QgsVectorLayer
)

from .staging import StagingStore
from .styling import apply_layer_style


class GeodataImporter:
    def __init__(self, db):
        self.db = db
        self.store = StagingStore(db)
        self.store.ensure_schema()

    def import_vector(self, layer, table_name, source_url="", license_text="",
                      target_crs_authid="EPSG:4326", source_type="vector",
                      style_mode="auto", style_field=None, style_profile="auto"):
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            raise ValueError("Выберите корректный векторный слой QGIS.")
        if not layer.isSpatial():
            raise ValueError("Табличные слои без геометрии пока не поддерживаются.")

        target_crs = QgsCoordinateReferenceSystem(target_crs_authid)
        if not target_crs.isValid():
            raise ValueError("Неизвестная целевая система координат: " + target_crs_authid)
        if not layer.crs().isValid():
            raise ValueError("У исходного слоя не задана система координат.")

        table = self.store.unique_table_name(table_name or layer.name())
        batch_id = self.store.create_batch(
            table, layer.name(), source_url or None, license_text,
            source_type, layer.crs().authid(), target_crs.authid()
        )

        try:
            options = QgsVectorFileWriter.SaveVectorOptions()
            options.driverName = "PostgreSQL"
            options.layerName = table
            options.layerOptions = [
                "SCHEMA=staging", "LAUNDER=YES",
                "FID=id", "GEOMETRY_NAME=geom"
            ]
            options.fileEncoding = "UTF-8"
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
            )
            options.ct = QgsCoordinateTransform(
                layer.crs(), target_crs, QgsProject.instance()
            )

            result = QgsVectorFileWriter.writeAsVectorFormatV3(
                layer, self.store.connection_string(),
                QgsProject.instance().transformContext(), options
            )
            # В QGIS 4.2 writeAsVectorFormatV3 возвращает:
            # (errorCode, newFilename, newLayer, errorMessage).
            error_code = result[0]
            error_message = result[3] if len(result) > 3 else ""
            if error_code != QgsVectorFileWriter.WriterError.NoError:
                raise RuntimeError(
                    error_message or "Ошибка записи слоя в PostGIS (код {}).".format(error_code)
                )

            loaded = self.store.load_layer(table, layer.name() + " [staging]")
            count = loaded.featureCount()
            self.store.finish_batch(batch_id, table, count)
            loaded.setName(layer.name() + " [PostGIS staging]")

            # Оформление выполняется после успешной записи и открытия таблицы.
            # Ошибка символики не должна помечать успешно импортированные данные
            # как неудачный пакет.
            try:
                style_message = apply_layer_style(
                    loaded, style_mode, style_field, style_profile
                )
            except Exception as style_error:
                style_message = "Данные импортированы, но оформление не применено: {}".format(
                    style_error
                )
            loaded.setCustomProperty(
                "arctic_uav_gis/style_message", style_message
            )
            return loaded, batch_id, table, count
        except Exception as exc:
            self.store.fail_batch(batch_id, exc)
            raise
