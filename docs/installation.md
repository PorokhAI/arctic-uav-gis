# Установка

1. Установите Docker Desktop и выполните в корне репозитория: docker compose up -d.
2. Проверьте контейнер: docker compose ps.
3. Подключитесь из QGIS DB Manager: localhost:5432, база arctic_uav_gis, пользователь arctic, пароль arctic_dev_password.
4. Проверьте расширение запросом SELECT PostGIS_Full_Version();.
5. Скопируйте plugin/arctic_uav_gis в python/plugins активного профиля QGIS.
6. Перезапустите QGIS и включите Arctic UAV GIS в менеджере модулей.
7. Укажите реквизиты БД в окне плагина и нажмите «Проверить подключение».

Скрипты в database/init и database/seeds выполняются автоматически только при первом создании тома. Для пересоздания тестовой БД docker compose down -v удалит том с данными; затем выполните docker compose up -d.

Плагин использует psycopg2 из Python-окружения QGIS. Способ установки зависит от дистрибутива QGIS.
