"""Векторизация растров средствами QGIS Processing / GDAL."""
from qgis.core import (
    QgsApplication, QgsProcessing, QgsRasterLayer, QgsVectorLayer
)

from .importer import GeodataImporter


class RasterVectorizer:
    def __init__(self, db):
        self.importer = GeodataImporter(db)

    def polygonize(self, raster_layer, table_name, band=1, field_name="DN",
                   eight_connected=False, source_url="", license_text="",
                   target_crs_authid="EPSG:4326", style_mode="auto",
                   style_field=None):
        if not isinstance(raster_layer, QgsRasterLayer) or not raster_layer.isValid():
            raise ValueError("Выберите корректный растровый слой QGIS.")
        if band < 1 or band > raster_layer.bandCount():
            raise ValueError("Номер канала отсутствует в выбранном растре.")
        if not field_name or not field_name.replace("_", "").isalnum() or field_name[0].isdigit():
            raise ValueError("Некорректное имя поля атрибута класса.")

        algorithm = QgsApplication.processingRegistry().algorithmById(
            "gdal:polygonize"
        )
        if algorithm is None:
            try:
                import processing  # noqa: F401
            except ImportError as exc:
                raise RuntimeError(
                    "Модуль QGIS Processing недоступен. Включите плагин Processing."
                ) from exc
            algorithm = QgsApplication.processingRegistry().algorithmById(
                "gdal:polygonize"
            )
        if algorithm is None:
            raise RuntimeError(
                "Алгоритм gdal:polygonize не зарегистрирован. "
                "Проверьте установку GDAL и включение провайдера GDAL в Processing."
            )

        import processing
        result = processing.run("gdal:polygonize", {
            "INPUT": raster_layer,
            "BAND": band,
            "FIELD": field_name,
            "EIGHT_CONNECTEDNESS": bool(eight_connected),
            "OUTPUT": QgsProcessing.TEMPORARY_OUTPUT
        })
        output_path = result.get("OUTPUT")
        if not output_path:
            raise RuntimeError("GDAL Polygonize не вернул путь к выходному слою.")

        vector_layer = QgsVectorLayer(
            output_path, raster_layer.name() + " polygonized", "ogr"
        )
        if not vector_layer.isValid():
            raise RuntimeError(
                "GDAL завершил обработку, но результат не удалось открыть как векторный слой."
            )

        imported, batch_id, table, count = self.importer.import_vector(
            vector_layer,
            table_name or raster_layer.name() + "_polygonized",
            source_url or raster_layer.source(),
            license_text,
            target_crs_authid,
            source_type="raster_polygonize",
            style_mode=style_mode,
            style_field=style_field or field_name,
            style_profile="auto",
        )
        return imported, batch_id, table, count
