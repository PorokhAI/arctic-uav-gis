SET search_path TO arctic, public;
INSERT INTO operators(operator_id,full_name,organization,email) VALUES
(1,'Алексей Иванов','Арктический исследовательский центр','a.ivanov@example.test'),
(2,'Мария Петрова','Арктический исследовательский центр','m.petrova@example.test');
INSERT INTO uavs(uav_id,name,model,serial_number,max_flight_minutes,max_range_m) VALUES
(1,'Север-01','Surveyor X4','ARCTIC-UAV-001',90,25000),
(2,'Север-02','Surveyor X4','ARCTIC-UAV-002',75,18000);
INSERT INTO sensors(sensor_id,name,sensor_type,manufacturer,measurement_unit) VALUES
(1,'GNSS-приёмник','navigation','Demo Instruments','degree'),
(2,'Термодатчик','temperature','Demo Instruments','°C'),
(3,'Барометр','pressure','Demo Instruments','hPa');
INSERT INTO ground_stations(station_id,name,location,description) VALUES
(1,'Станция Архангельск (условная)',ST_SetSRID(ST_MakePoint(40.5167,64.5333),4326),'Синтетическая точка'),
(2,'Полевой пункт (условный)',ST_SetSRID(ST_MakePoint(40.6500,64.6000),4326),'Синтетическая точка');
INSERT INTO flights(flight_id,uav_id,operator_id,start_station_id,flight_code,started_at,finished_at,status) VALUES
(1,1,1,1,'ARCTIC-DEMO-001','2026-06-10 09:00:00+00','2026-06-10 09:42:00+00','completed'),
(2,2,2,2,'ARCTIC-DEMO-002','2026-06-11 10:00:00+00','2026-06-11 10:35:00+00','completed');
INSERT INTO flight_routes(flight_id,route_geom,route_type) VALUES
(1,ST_GeomFromText('LINESTRING(40.5167 64.5333,40.5600 64.5500,40.6100 64.5700)',4326),'actual'),
(2,ST_GeomFromText('LINESTRING(40.6500 64.6000,40.6200 64.5700,40.5900 64.5500)',4326),'actual');
INSERT INTO route_points(flight_id,sequence_no,recorded_at,position,altitude_m,speed_mps) VALUES
(1,0,'2026-06-10 09:00:00+00',ST_SetSRID(ST_MakePoint(40.5167,64.5333,20),4326),20,0),
(1,1,'2026-06-10 09:15:00+00',ST_SetSRID(ST_MakePoint(40.5600,64.5500,120),4326),120,12),
(1,2,'2026-06-10 09:42:00+00',ST_SetSRID(ST_MakePoint(40.6100,64.5700,110),4326),110,10),
(2,0,'2026-06-11 10:00:00+00',ST_SetSRID(ST_MakePoint(40.6500,64.6000,20),4326),20,0),
(2,1,'2026-06-11 10:18:00+00',ST_SetSRID(ST_MakePoint(40.6200,64.5700,100),4326),100,11),
(2,2,'2026-06-11 10:35:00+00',ST_SetSRID(ST_MakePoint(40.5900,64.5500,90),4326),90,9);
INSERT INTO restriction_zones(zone_id,name,zone_type,description,zone_geom) VALUES
(1,'Демонстрационная ограниченная зона','restricted','Условная зона, не официальная геозона',
 ST_Multi(ST_GeomFromText('POLYGON((40.575 64.555,40.595 64.555,40.595 64.570,40.575 64.570,40.575 64.555))',4326))),
(2,'Демонстрационная запретная зона','prohibited','Условная зона, не официальная геозона',
 ST_Multi(ST_GeomFromText('POLYGON((40.630 64.585,40.645 64.585,40.645 64.595,40.630 64.595,40.630 64.585))',4326)));
INSERT INTO flight_sensor_data(flight_id,sensor_id,measured_at,value,position) VALUES
(1,2,'2026-06-10 09:15:00+00',-4.25,ST_SetSRID(ST_MakePoint(40.5600,64.5500),4326)),
(1,3,'2026-06-10 09:15:00+00',1008.2,ST_SetSRID(ST_MakePoint(40.5600,64.5500),4326)),
(2,2,'2026-06-11 10:18:00+00',-6.1,ST_SetSRID(ST_MakePoint(40.6200,64.5700),4326));
SELECT setval(pg_get_serial_sequence('arctic.operators','operator_id'),2);
SELECT setval(pg_get_serial_sequence('arctic.uavs','uav_id'),2);
SELECT setval(pg_get_serial_sequence('arctic.sensors','sensor_id'),3);
SELECT setval(pg_get_serial_sequence('arctic.ground_stations','station_id'),2);
SELECT setval(pg_get_serial_sequence('arctic.flights','flight_id'),2);
SELECT setval(pg_get_serial_sequence('arctic.restriction_zones','zone_id'),2);
