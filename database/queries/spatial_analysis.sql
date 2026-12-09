-- Геометрия хранится в EPSG:4326; метрические операции выполняются в EPSG:3413.

-- 1. Буфер маршрута. Параметры: :route_id, :buffer_m.
SELECT r.route_id, f.flight_code,
       ST_Buffer(ST_Transform(r.route_geom,3413), :buffer_m) AS geom
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
WHERE r.route_id=:route_id;

-- 2. Пересечение маршрутов с зонами ограничений.
-- Проверка ST_Intersects в исходной CRS (4326) использует GiST-индекс.
-- Геометрия пересечения рассчитывается в EPSG:3413 и возвращается в 4326.
WITH intersections AS (
    SELECT f.flight_code, r.route_id, z.zone_id, z.name, z.zone_type,
           z.zone_category, z.restriction_status, z.source_name, z.source_layer,
           ST_Intersection(
               ST_Transform(ST_Force2D(r.route_geom),3413),
               ST_Transform(ST_Force2D(z.zone_geom),3413)
           ) AS intersection_geom
    FROM arctic.flight_routes r
    JOIN arctic.flights f ON f.flight_id=r.flight_id
    JOIN arctic.restriction_zones z
      ON ST_Intersects(r.route_geom,z.zone_geom)
)
SELECT flight_code, route_id, zone_id, name, zone_type,
       zone_category, restriction_status, source_name, source_layer,
       ST_Transform(intersection_geom,4326) AS geom
FROM intersections
WHERE intersection_geom IS NOT NULL
  AND NOT ST_IsEmpty(intersection_geom);

-- 3. Поиск полётов в радиусе от заданной точки.
-- Параметры: :longitude, :latitude, :radius_m.
SELECT f.flight_code, s.name AS station,
       ST_Distance(ST_Transform(s.location,3413),
         ST_Transform(ST_SetSRID(ST_MakePoint(:longitude,:latitude),4326),3413)) AS distance_m,
       s.location AS geom
FROM arctic.flights f
JOIN arctic.ground_stations s ON s.station_id=f.start_station_id
WHERE ST_DWithin(ST_Transform(s.location,3413),
  ST_Transform(ST_SetSRID(ST_MakePoint(:longitude,:latitude),4326),3413), :radius_m);

-- 4. Длина маршрута в метрах.
SELECT f.flight_code, ST_Length(ST_Transform(r.route_geom,3413)) AS length_m,
       r.route_geom AS geom
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id;

-- 5. Площадь зон в квадратных километрах.
-- geography считает площадь на эллипсоиде и не привязывает расчёт
-- к локальной проекции, что подходит для зон разного расположения.
SELECT zone_id, name, zone_type, zone_category, restriction_status,
       source_name, source_layer,
       ST_Area(zone_geom::geography)/1000000.0 AS area_km2,
       zone_geom AS geom
FROM arctic.restriction_zones
WHERE zone_geom IS NOT NULL
  AND NOT ST_IsEmpty(zone_geom)
ORDER BY source_name NULLS LAST, zone_category NULLS LAST, name;

-- 6. Маршруты, целиком расположенные в заданной области.
-- Параметр :area_wkt — WKT-полигон в EPSG:4326.
SELECT f.flight_code, r.route_geom AS geom
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
WHERE ST_Within(ST_Transform(r.route_geom,3413),
  ST_Transform(ST_GeomFromText(:area_wkt,4326),3413));

-- 7. Завершённые полёты за период. Параметры: :date_from, :date_to.
SELECT f.flight_id, f.flight_code, f.started_at, f.finished_at,
       u.name AS uav_name, r.route_geom AS geom
FROM arctic.flights f
JOIN arctic.uavs u ON u.uav_id=f.uav_id
LEFT JOIN arctic.flight_routes r ON r.flight_id=f.flight_id
WHERE f.status='completed'
  AND f.started_at>=:date_from AND f.started_at<:date_to;
