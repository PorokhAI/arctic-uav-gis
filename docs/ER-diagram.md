# ER-диаграмма

```mermaid
erDiagram
    OPERATORS ||--o{ FLIGHTS : operates
    UAVS ||--o{ FLIGHTS : performs
    GROUND_STATIONS ||--o{ FLIGHTS : starts
    FLIGHTS ||--o| FLIGHT_ROUTES : has
    FLIGHTS ||--o{ ROUTE_POINTS : contains
    FLIGHTS ||--o{ FLIGHT_SENSOR_DATA : records
    SENSORS ||--o{ FLIGHT_SENSOR_DATA : measures
```

Девять сущностей: operators, uavs, sensors, ground_stations, flights, flight_routes, route_points, restriction_zones, flight_sensor_data. Связи 1:M заданы внешними ключами. Зоны ограничений связываются с маршрутами пространственным отношением пересечения.
