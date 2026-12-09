QUERIES = {
    "Пересечения маршрутов с зонами": """
        WITH intersections AS (
            SELECT
                f.flight_code,
                r.route_id,
                z.zone_id,
                z.name AS zone_name,
                z.zone_type,
                z.zone_category,
                z.restriction_status,
                z.source_name,
                z.source_layer,
                ST_Intersection(
                    ST_Transform(ST_Force2D(r.route_geom), 3413),
                    ST_Transform(ST_Force2D(z.zone_geom), 3413)
                ) AS intersection_geom
            FROM arctic.flight_routes r
            JOIN arctic.flights f ON f.flight_id = r.flight_id
            JOIN arctic.restriction_zones z
              ON ST_Intersects(r.route_geom, z.zone_geom)
            WHERE r.route_geom IS NOT NULL
              AND z.zone_geom IS NOT NULL
        )
        SELECT
            flight_code,
            route_id,
            zone_id,
            zone_name,
            zone_type,
            zone_category,
            restriction_status,
            source_name,
            source_layer,
            ST_AsText(ST_Transform(intersection_geom, 4326)) AS geometry_wkt
        FROM intersections
        WHERE intersection_geom IS NOT NULL
          AND NOT ST_IsEmpty(intersection_geom)
    """,
    "Длина маршрутов": """
        SELECT f.flight_code,
               round(ST_Length(ST_Transform(r.route_geom,3413))::numeric,2) AS length_m,
               ST_AsText(r.route_geom) AS geometry_wkt
        FROM arctic.flight_routes r
        JOIN arctic.flights f ON f.flight_id=r.flight_id
    """,
    "Площадь зон ограничений": """
        SELECT
            zone_id,
            name,
            zone_type,
            zone_category,
            restriction_status,
            source_name,
            source_layer,
            round((ST_Area(zone_geom::geography) / 1000000)::numeric, 4) AS area_km2,
            ST_AsText(zone_geom) AS geometry_wkt
        FROM arctic.restriction_zones
        WHERE zone_geom IS NOT NULL
          AND NOT ST_IsEmpty(zone_geom)
        ORDER BY source_name NULLS LAST, zone_category NULLS LAST, name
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
