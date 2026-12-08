\echo '=== PostGIS extension ==='
SELECT PostGIS_Full_Version();

\echo '=== Entity row counts ==='
SELECT 'operators' AS entity, count(*) FROM arctic.operators
UNION ALL SELECT 'uavs', count(*) FROM arctic.uavs
UNION ALL SELECT 'sensors', count(*) FROM arctic.sensors
UNION ALL SELECT 'ground_stations', count(*) FROM arctic.ground_stations
UNION ALL SELECT 'flights', count(*) FROM arctic.flights
UNION ALL SELECT 'flight_routes', count(*) FROM arctic.flight_routes
UNION ALL SELECT 'route_points', count(*) FROM arctic.route_points
UNION ALL SELECT 'restriction_zones', count(*) FROM arctic.restriction_zones
UNION ALL SELECT 'flight_sensor_data', count(*) FROM arctic.flight_sensor_data
ORDER BY entity;

\echo '=== 1. Route buffer: valid and has positive area ==='
SELECT route_id,
       ST_IsValid(ST_Buffer(ST_Transform(route_geom,3413),500)) AS buffer_is_valid,
       ST_Area(ST_Buffer(ST_Transform(route_geom,3413),500)) > 0 AS buffer_has_area
FROM arctic.flight_routes
WHERE route_id=1;

\echo '=== 2. Route / restriction-zone intersections ==='
SELECT f.flight_code, z.name, z.zone_type,
       ST_Intersects(ST_Transform(r.route_geom,3413),
                     ST_Transform(z.zone_geom,3413)) AS intersects
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
JOIN arctic.restriction_zones z
  ON ST_Intersects(ST_Transform(r.route_geom,3413),
                   ST_Transform(z.zone_geom,3413))
ORDER BY f.flight_code, z.zone_id;

\echo '=== 3. Stations within 1000 m of the demo point ==='
SELECT s.name,
       round(ST_Distance(ST_Transform(s.location,3413),
         ST_Transform(ST_SetSRID(ST_MakePoint(40.5167,64.5333),4326),3413))::numeric,2) AS distance_m
FROM arctic.ground_stations s
WHERE ST_DWithin(ST_Transform(s.location,3413),
  ST_Transform(ST_SetSRID(ST_MakePoint(40.5167,64.5333),4326),3413),1000);

\echo '=== 4. Route lengths in metres ==='
SELECT f.flight_code,
       round(ST_Length(ST_Transform(r.route_geom,3413))::numeric,2) AS length_m
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id
ORDER BY f.flight_code;

\echo '=== 5. Restriction-zone areas in square kilometres ==='
SELECT name, zone_type,
       round((ST_Area(ST_Transform(zone_geom,3413))/1000000)::numeric,4) AS area_km2
FROM arctic.restriction_zones
ORDER BY zone_id;

\echo '=== 6. Routes fully inside the test polygon ==='
SELECT f.flight_code,
       ST_Within(ST_Transform(r.route_geom,3413),
         ST_Transform(ST_GeomFromText(
           'POLYGON((40.45 64.48,40.72 64.48,40.72 64.68,40.45 64.68,40.45 64.48))',4326),3413)
       ) AS route_is_inside
FROM arctic.flight_routes r
JOIN arctic.flights f ON f.flight_id=r.flight_id;

\echo '=== 7. Completed flights ==='
SELECT f.flight_code, f.started_at, f.finished_at, u.name AS uav_name
FROM arctic.flights f
JOIN arctic.uavs u ON u.uav_id=f.uav_id
WHERE f.status='completed'
ORDER BY f.started_at;
