QUERIES = {
    "Пересечения маршрутов с зонами": """
        SELECT f.flight_code, z.name AS zone_name, z.zone_type,
               ST_AsText(ST_Transform(
                   ST_Intersection(ST_Transform(r.route_geom,3413),
                                   ST_Transform(z.zone_geom,3413)),
                   4326
               )) AS geometry_wkt
        FROM arctic.flight_routes r
        JOIN arctic.flights f ON f.flight_id=r.flight_id
        JOIN arctic.restriction_zones z
          ON ST_Intersects(ST_Transform(r.route_geom,3413),ST_Transform(z.zone_geom,3413))
    """,
    "Длина маршрутов": """
        SELECT f.flight_code,
               round(ST_Length(ST_Transform(r.route_geom,3413))::numeric,2) AS length_m,
               ST_AsText(r.route_geom) AS geometry_wkt
        FROM arctic.flight_routes r
        JOIN arctic.flights f ON f.flight_id=r.flight_id
    """,
    "Площадь зон ограничений": """
        SELECT name, zone_type,
               round((ST_Area(ST_Transform(zone_geom,3413))/1000000)::numeric,4) AS area_km2,
               ST_AsText(zone_geom) AS geometry_wkt
        FROM arctic.restriction_zones
    """,
    "Завершённые полёты": """
        SELECT f.flight_code, f.started_at, u.name AS uav_name,
               ST_AsText(r.route_geom) AS geometry_wkt
        FROM arctic.flights f
        JOIN arctic.uavs u ON u.uav_id=f.uav_id
        LEFT JOIN arctic.flight_routes r ON r.flight_id=f.flight_id
        WHERE f.status='completed'
        ORDER BY f.started_at DESC
    """,
    "Поиск в радиусе от станции": """
        SELECT f.flight_code, s.name AS station,
               round(ST_Distance(ST_Transform(s.location,3413),
                 ST_Transform(ST_SetSRID(ST_MakePoint(%(lon)s,%(lat)s),4326),3413))::numeric,2) AS distance_m,
               ST_AsText(s.location) AS geometry_wkt
        FROM arctic.flights f
        JOIN arctic.ground_stations s ON s.station_id=f.start_station_id
        WHERE ST_DWithin(ST_Transform(s.location,3413),
          ST_Transform(ST_SetSRID(ST_MakePoint(%(lon)s,%(lat)s),4326),3413),%(radius)s)
    """,
    "Буфер маршрута": """
        SELECT f.flight_code,
               ST_AsText(ST_Transform(ST_Buffer(ST_Transform(r.route_geom,3413),%(radius)s),4326)) AS geometry_wkt
        FROM arctic.flight_routes r
        JOIN arctic.flights f ON f.flight_id=r.flight_id
    """,
}
