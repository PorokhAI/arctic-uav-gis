-- Геометрия хранится в EPSG:4326; метрические операции выполняются в EPSG:3413.

-- 1. Буфер маршрута. Параметры: :route_id, :buffer_m.
SELECT r.route_id, f.flight_code,
       ST_Buffer(ST_Transform(r.route_geom,3413), :buffer_m) AS geom
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
WHERE r.route_id=:route_id;

-- 2. Пересечение маршрутов с зонами ограничений.
SELECT f.flight_code, z.zone_id, z.name, z.zone_type,
       ST_Intersection(ST_Transform(r.route_geom,3413),
                       ST_Transform(z.zone_geom,3413)) AS geom
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
JOIN arctic.restriction_zones z
  ON ST_Intersects(ST_Transform(r.route_geom,3413),
                   ST_Transform(z.zone_geom,3413));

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
SELECT zone_id, name, zone_type,
       ST_Area(ST_Transform(zone_geom,3413))/1000000.0 AS area_km2,
       zone_geom AS geom
FROM arctic.restriction_zones;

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
