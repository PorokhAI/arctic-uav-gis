"""Автоматическая тематическая символика для импортированных слоёв QGIS."""
import math

from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsRendererCategory,
    QgsRendererRange,
    QgsSingleSymbolRenderer,
    QgsWkbTypes,
)

WORLD_COVER_CLASSES = {
    10: ("Деревья", "#006400"),
    20: ("Кустарники", "#ffbb22"),
    30: ("Травянистая растительность", "#ffff4c"),
    40: ("Сельскохозяйственные угодья", "#f096ff"),
    50: ("Застроенные территории", "#fa0000"),
    60: ("Оголённые почвы и разреженная растительность", "#b4b4b4"),
    70: ("Снег и лёд", "#f0f0f0"),
    80: ("Постоянные водоёмы", "#0064c8"),
    90: ("Травянистые заболоченные территории", "#0096a0"),
    95: ("Мангровая растительность", "#00cf75"),
    100: ("Мхи и лишайники", "#fae6a0"),
}

_CATEGORY_FIELDS = {
    "dn", "class", "class_id", "class_code", "landcover", "land_cover",
    "category", "category_id", "type", "zone_type", "status", "priority",
    "code", "value",
}
_NUMERIC_FIELD_HINTS = (
    "elevation", "altitude", "height", "depth", "temperature", "temp",
    "speed", "distance", "length", "area", "density", "score", "measure",
    "concentration", "pressure", "humidity",
)
_GENERIC_COLORS = [
    "#4477aa", "#ee6677", "#228833", "#ccbb44", "#66ccee",
    "#aa3377", "#bbbbbb", "#44aa99", "#ddaa33", "#8866aa",
]
_GRADUATED_COLORS = [
    "#ffffcc", "#a1dab4", "#41b6c4", "#2c7fb8", "#253494",
]


def _color_string(hex_color):
    color = QColor(hex_color)
    return "{},{},{},{}".format(
        color.red(), color.green(), color.blue(), color.alpha()
    )


def _symbol_for_layer(layer, hex_color):
    geometry_type = QgsWkbTypes.geometryType(layer.wkbType())
    color = _color_string(hex_color)

    if geometry_type == QgsWkbTypes.PolygonGeometry:
        return QgsFillSymbol.createSimple({
            "color": color,
            "outline_color": "55,55,55,180",
            "outline_width": "0.15",
        })
    if geometry_type == QgsWkbTypes.LineGeometry:
        return QgsLineSymbol.createSimple({
            "line_color": color,
            "line_width": "0.45",
        })
    return QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": color,
        "outline_color": "45,45,45,220",
        "outline_width": "0.2",
        "size": "2",
    })


def _field_index(layer, field_name):
    if not field_name:
        return -1
    return layer.fields().indexFromName(field_name)


def _unique_values(layer, field_index, limit=25):
    return layer.uniqueValues(field_index, limit)


def _worldcover_label(value, use_worldcover):
    if use_worldcover:
        try:
            code = int(value)
            if code in WORLD_COVER_CLASSES:
                return "{} — {}".format(code, WORLD_COVER_CLASSES[code][0])
        except (TypeError, ValueError):
            pass
    return str(value)


def _apply_categorized(layer, field_name, values, use_worldcover=False):
    categories = []
    ordered_values = sorted(values, key=lambda value: (str(type(value)), str(value)))
    for index, value in enumerate(ordered_values):
        if use_worldcover:
            try:
                color = WORLD_COVER_CLASSES[int(value)][1]
            except (KeyError, TypeError, ValueError):
                color = _GENERIC_COLORS[index % len(_GENERIC_COLORS)]
        else:
            color = _GENERIC_COLORS[index % len(_GENERIC_COLORS)]

        categories.append(QgsRendererCategory(
            value,
            _symbol_for_layer(layer, color),
            _worldcover_label(value, use_worldcover),
        ))

    layer.setRenderer(QgsCategorizedSymbolRenderer(field_name, categories))
    layer.triggerRepaint()
    return len(categories)


def _numeric_values(layer, field_index):
    values = []
    for feature in layer.getFeatures():
        value = feature.attribute(field_index)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            values.append(number)
    return values


def _apply_graduated(layer, field_name, values):
    minimum, maximum = min(values), max(values)
    if minimum == maximum:
        return _apply_categorized(
            layer, field_name, set(values), use_worldcover=False
        )

    class_count = min(5, len(set(values)))
    interval = (maximum - minimum) / class_count
    ranges = []

    for index in range(class_count):
        lower = minimum + interval * index
        upper = maximum if index == class_count - 1 else minimum + interval * (index + 1)
        label = "{:.3g} – {:.3g}".format(lower, upper)
        ranges.append(QgsRendererRange(
            lower,
            upper,
            _symbol_for_layer(layer, _GRADUATED_COLORS[index]),
            label,
        ))

    layer.setRenderer(QgsGraduatedSymbolRenderer(field_name, ranges))
    layer.triggerRepaint()
    return class_count


def _auto_field(layer, preferred_field=None):
    """Выбирает подходящее поле, не используя идентификаторы и служебные поля."""
    if _field_index(layer, preferred_field) >= 0:
        return preferred_field

    fields = list(layer.fields())
    for field in fields:
        normalized = field.name().lower()
        if normalized in _CATEGORY_FIELDS:
            index = _field_index(layer, field.name())
            if 1 < len(_unique_values(layer, index)) <= 24:
                return field.name()

    for field in fields:
        normalized = field.name().lower()
        if normalized in {"id", "fid", "ogc_fid", "import_batch_id"}:
            continue
        if any(hint in normalized for hint in _NUMERIC_FIELD_HINTS) and field.isNumeric():
            return field.name()

    return None


def apply_layer_style(layer, mode="auto", field_name=None, profile="auto"):
    """Применяет выбранный стиль и возвращает пояснение для диалога.

    mode: auto, categorized, graduated или none.
    profile=auto включает палитру ESA WorldCover, если поле содержит её коды.
    Ошибка оформления не отменяет уже завершённый импорт данных.
    """
    if mode == "none":
        return "Оставлена стандартная символика QGIS."

    selected_field = field_name
    if mode == "auto":
        selected_field = _auto_field(layer, field_name)
        if not selected_field:
            return "Подходящее поле классификации не найдено; оставлена стандартная символика."

    field_index = _field_index(layer, selected_field)
    if field_index < 0:
        return "Поле «{}» не найдено; оставлена стандартная символика.".format(
            selected_field or ""
        )

    field = layer.fields().at(field_index)
    values = _unique_values(layer, field_index, 25)
    if not values:
        return "Поле «{}» не содержит значений для классификации.".format(selected_field)

    if mode in ("auto", "categorized"):
        if mode == "categorized" or len(values) <= 24:
            use_worldcover = (
                profile == "worldcover"
                or (
                    profile == "auto"
                    and selected_field.lower() in {"dn", "class", "class_id"}
                    and all(
                        isinstance(value, (int, float))
                        and int(value) in WORLD_COVER_CLASSES
                        for value in values
                    )
                )
            )
            count = _apply_categorized(
                layer, selected_field, values, use_worldcover
            )
            profile_name = " ESA WorldCover" if use_worldcover else ""
            return "Уникальные значения: {} категорий{}.".format(count, profile_name)

        if field.isNumeric():
            numeric = _numeric_values(layer, field_index)
            if len(numeric) >= 2:
                count = _apply_graduated(layer, selected_field, numeric)
                return "Градуированная символика: {} диапазонов.".format(count)

        return "Для поля «{}» слишком много категорий; оставлена стандартная символика.".format(
            selected_field
        )

    if mode == "graduated":
        if not field.isNumeric():
            return "Поле «{}» не является числовым; градуировка не применена.".format(
                selected_field
            )
        numeric = _numeric_values(layer, field_index)
        if len(set(numeric)) < 2:
            return "Недостаточно различных числовых значений для градуировки."
        count = _apply_graduated(layer, selected_field, numeric)
        return "Градуированная символика: {} диапазонов.".format(count)

    return "Неизвестный режим символики; оставлена стандартная символика."
