# Совместимость с QGIS 4.2.3

## Целевая среда

Текущая версия плагина ориентирована на QGIS 4.2.x, включая 4.2.3, и Qt 6 / PyQt6. В metadata.txt установлено qgisMinimumVersion=4.2 и qgisMaximumVersion=4.99.

Это объявление диапазона совместимости для менеджера плагинов, а не доказательство фактического запуска на каждой сборке. Для QGIS 4 важно явно указывать верхнюю границу версии. Устаревший флаг supportsQt6=True не используется.

## Изменения для Qt 6 / QGIS 4

- QAction импортируется из qgis.PyQt.QtGui.
- Qt-импорты идут через qgis.PyQt, без прямых импортов PyQt5.
- Для типа полей таблицы результатов используется QMetaType.Type.QString вместо QVariant.String.
- Для кнопки закрытия используется QDialogButtonBox.StandardButton.Close.
- Для модальных диалогов используется exec().
- Экспорт векторных данных использует QgsVectorFileWriter.writeAsVectorFormatV3 и scoped enum-значения.
- Разбор результата writeAsVectorFormatV3 учитывает четыре элемента: код ошибки, новое имя файла, новое имя слоя и текст ошибки.

## Проверка на Windows

Откройте OSGeo4W Shell, соответствующую установленной QGIS 4.2.3. Не используйте обычный системный Python: он может не видеть PyQGIS и библиотеки Qt.

### 1. Проверка версии и импортов

В OSGeo4W Shell выполните:

```powershell
python-qgis -c "from qgis.core import Qgis; from qgis.PyQt.QtCore import QT_VERSION_STR; print('QGIS:', Qgis.QGIS_VERSION); print('Qt:', QT_VERSION_STR)"
```

Ожидается QGIS 4.2.3 и Qt 6. Проверьте зависимости:

```powershell
python-qgis -c "import psycopg2, processing; from osgeo import gdal; print('psycopg2 OK'); print('GDAL:', gdal.VersionInfo('--version'))"
```

Если команда python-qgis отсутствует, используйте Python из OSGeo4W Shell, который поставляется вместе с QGIS, и проверьте, что qgis.core импортируется.

### 2. Проверка синтаксиса

Из корня репозитория:

```powershell
python -m compileall -q plugin/arctic_uav_gis
```

Это проверяет синтаксис Python, но не загружает PyQGIS-модули и не заменяет запуск внутри QGIS.

### 3. Проверка Qt6-совместимости

Проект QGIS поддерживает pyqgis4-checker. Из корня репозитория запустите в PowerShell:

```powershell
docker run --rm --pull always --user 0:0 --workdir /workspace `
  -v "${PWD}:/workspace" `
  ghcr.io/qgis/pyqgis4-checker:main-ubuntu `
  pyqt5_to_pyqt6.py --dry_run --logfile /workspace/pyqt6_checker.log plugin/arctic_uav_gis
```

Сначала используйте dry-run и изучите отчёт. Не применяйте автоматическое преобразование без просмотра diff.

## Интеграционный тест в QGIS 4.2.3

1. Установите обновлённую папку plugin/arctic_uav_gis в активный профиль QGIS 4.2.3.
2. Перезапустите QGIS и включите Arctic UAV GIS в менеджере плагинов.
3. Убедитесь, что плагин появляется в меню и открывает главное окно.
4. Запустите проектную БД командой docker compose up -d.
5. Проверьте соединение с PostgreSQL/PostGIS из плагина.
6. Добавьте небольшой GeoJSON или GeoPackage с точками, линиями или полигонами и импортируйте его в staging.
7. Проверьте запись в staging.import_batches и откройте добавленный PostGIS-слой.
8. Добавьте небольшой одноканальный тематический GeoTIFF и выполните GDAL Polygonize.
9. Убедитесь, что векторный результат появился в QGIS и в staging.
10. Запустите один аналитический запрос из исходного модуля.

## Известные условия и ограничения

- Подключение SQL-аналитики и журналирования использует psycopg2. Пакет должен быть доступен именно в Python-окружении QGIS.
- Запись геометрии выполняется GDAL/OGR PostgreSQL driver. Он должен присутствовать в сборке QGIS.
- Для растров требуется включённый Processing и алгоритм gdal:polygonize.
- Поддержка QGIS 4.2.3 адаптирована по API и статически просмотрена, но интеграционный запуск на пользовательской машине не выполнялся. Считать плагин полностью проверенным можно только после успешного прохождения шагов выше.
- Существующие таблицы схемы arctic не меняются. Новые исходные данные записываются в staging.
