"""Импорт JSON-телеметрии БПЛА в предметную схему arctic."""
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone


FOLDER_NAMES = ("flightplan_drone1", "flightplan_drone2")
SENSOR_DEFINITIONS = {
    "batteryPercentage": ("Заряд батареи", "battery", "%"),
    "distanceToHome": ("Расстояние до домашней точки", "distance", "m"),
    "headingDroneDegress": ("Курс БПЛА", "heading", "degree"),
    "gimbal_PITCH": ("Наклон подвеса", "gimbal_pitch", "degree"),
    "gimbal_YAW": ("Поворот подвеса", "gimbal_yaw", "degree"),
    "gimbal_ROLL": ("Крен подвеса", "gimbal_roll", "degree"),
    "isInMission": ("Состояние миссии", "mission_state", "boolean (0/1)"),
    "currentWaypointMissionPlanner": ("Текущая точка миссии", "waypoint", "index"),
}


def _timestamp_from_filename(filename):
    match = re.fullmatch(r"message_(\d+)\.json", filename, re.IGNORECASE)
    if not match:
        raise ValueError("Некорректное имя файла телеметрии: " + filename)
    milliseconds = int(match.group(1))
    return (
        datetime.fromtimestamp(milliseconds // 1000, tz=timezone.utc)
        + timedelta(milliseconds=milliseconds % 1000)
    )


def _number(value, field, filename):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{}: поле {} должно быть числом.".format(filename, field))
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("{}: поле {} содержит некорректное число.".format(filename, field))
    return result


class FlightTelemetryImporter:
    """Проверяет и загружает два набора JSON-сообщений телеметрии."""

    def __init__(self, db):
        self.db = db

    @staticmethod
    def load_flights(root_directory):
        root = os.path.abspath(root_directory)
        if not os.path.isdir(root):
            raise ValueError("Выбранный каталог не существует.")

        flights = []
        for folder_name in FOLDER_NAMES:
            folder = os.path.join(root, folder_name)
            if not os.path.isdir(folder):
                raise ValueError("Не найдена папка {}.".format(folder_name))

            filenames = sorted(
                name for name in os.listdir(folder)
                if name.lower().endswith(".json")
            )
            if len(filenames) < 2:
                raise ValueError("В папке {} должно быть не менее двух JSON-файлов.".format(folder_name))

            records = []
            expected_drone_id = folder_name.replace("flightplan_", "")
            for filename in filenames:
                path = os.path.join(folder, filename)
                try:
                    with open(path, "r", encoding="utf-8-sig") as source:
                        payload = json.load(source)
                except Exception as exc:
                    raise ValueError("Ошибка чтения {}: {}".format(filename, exc)) from exc

                if not isinstance(payload, dict):
                    raise ValueError("{}: JSON должен содержать объект.".format(filename))
                if payload.get("droneID") != expected_drone_id:
                    raise ValueError(
                        "{}: droneID не соответствует папке {}.".format(filename, folder_name)
                    )

                longitude = _number(payload.get("aircraftLongitude"), "aircraftLongitude", filename)
                latitude = _number(payload.get("aircraftLatitude"), "aircraftLatitude", filename)
                altitude = _number(payload.get("aircraftAltitude"), "aircraftAltitude", filename)
                if not -180 <= longitude <= 180 or not -90 <= latitude <= 90:
                    raise ValueError("{}: координаты выходят за допустимые пределы.".format(filename))
                if altitude < -500:
                    raise ValueError("{}: недопустимая высота.".format(filename))

                for field in ("batteryPercentage", "distanceToHome",
                              "headingDroneDegress", "gimbal_PITCH",
                              "gimbal_YAW", "gimbal_ROLL"):
                    if payload.get(field) is not None:
                        _number(payload[field], field, filename)

                battery = payload.get("batteryPercentage")
                if battery is not None and not 0 <= float(battery) <= 100:
                    raise ValueError("{}: заряд батареи должен быть от 0 до 100.".format(filename))

                records.append({
                    "timestamp": _timestamp_from_filename(filename),
                    "filename": filename,
                    "payload": payload,
                    "longitude": longitude,
                    "latitude": latitude,
                    "altitude": altitude,
                })

            records.sort(key=lambda item: item["timestamp"])
            for previous, current in zip(records, records[1:]):
                if current["timestamp"] <= previous["timestamp"]:
                    raise ValueError("Обнаружены повторяющиеся временные метки в {}.".format(folder_name))

            flights.append({
                "folder": folder_name,
                "drone_id": expected_drone_id,
                "flight_code": "JSON-{}-20250714".format(expected_drone_id.upper()),
                "records": records,
            })

        return flights

    def import_flights(self, flights):
        """Импортирует оба полёта одной транзакцией."""
        try:
            from psycopg2.extras import Json
        except ImportError as exc:
            raise RuntimeError("В Python QGIS не найден модуль psycopg2.extras.") from exc

        results = []
        with self.db.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT to_regclass('arctic.flight_telemetry_raw')")
                if cursor.fetchone()[0] is None:
                    raise RuntimeError(
                        "Не найдена arctic.flight_telemetry_raw. "
                        "Примените миграцию 003_flight_telemetry_raw.sql."
                    )

                cursor.execute(
                    "SELECT operator_id FROM arctic.operators WHERE full_name = %s "
                    "ORDER BY operator_id LIMIT 1",
                    ("Оператор не указан (импорт телеметрии)",)
                )
                row = cursor.fetchone()
                if row:
                    operator_id = row[0]
                else:
                    cursor.execute(
                        "INSERT INTO arctic.operators(full_name, organization) "
                        "VALUES (%s, %s) RETURNING operator_id",
                        ("Оператор не указан (импорт телеметрии)",
                         "Не указано в исходном наборе данных")
                    )
                    operator_id = cursor.fetchone()[0]

                sensor_ids = {}
                for field, (name, sensor_type, unit) in SENSOR_DEFINITIONS.items():
                    cursor.execute(
                        "SELECT sensor_id FROM arctic.sensors "
                        "WHERE name = %s AND sensor_type = %s ORDER BY sensor_id LIMIT 1",
                        (name, sensor_type)
                    )
                    row = cursor.fetchone()
                    if row:
                        sensor_ids[field] = row[0]
                    else:
                        cursor.execute(
                            "INSERT INTO arctic.sensors(name, sensor_type, measurement_unit) "
                            "VALUES (%s, %s, %s) RETURNING sensor_id",
                            (name, sensor_type, unit)
                        )
                        sensor_ids[field] = cursor.fetchone()[0]

                for flight in flights:
                    records = flight["records"]
                    code = flight["flight_code"]
                    cursor.execute(
                        "SELECT 1 FROM arctic.flights WHERE flight_code = %s", (code,)
                    )
                    if cursor.fetchone():
                        raise ValueError("Полёт {} уже существует. Импорт отменён.".format(code))

                    cursor.execute(
                        "INSERT INTO arctic.uavs(name, model) VALUES (%s, %s) RETURNING uav_id",
                        (flight["drone_id"], "Не указана в исходных данных")
                    )
                    uav_id = cursor.fetchone()[0]

                    last_record = records[-1]
                    is_completed = last_record["payload"].get("isInMission") is False
                    status = "completed" if is_completed else "in_progress"
                    finished_at = last_record["timestamp"] if is_completed else None
                    notes = (
                        "Импортировано из локальных JSON-файлов телеметрии. "
                        "Исходные сообщения и missionPlan сохранены в "
                        "arctic.flight_telemetry_raw. Статус определён по последнему "
                        "значению isInMission."
                    )
                    cursor.execute(
                        "INSERT INTO arctic.flights "
                        "(uav_id, operator_id, flight_code, started_at, finished_at, status, notes) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING flight_id",
                        (uav_id, operator_id, code, records[0]["timestamp"],
                         finished_at, status, notes)
                    )
                    flight_id = cursor.fetchone()[0]

                    route_wkt = "LINESTRING({})".format(", ".join(
                        "{:.10f} {:.10f}".format(r["longitude"], r["latitude"])
                        for r in records
                    ))
                    cursor.execute(
                        "INSERT INTO arctic.flight_routes(flight_id, route_geom, route_type) "
                        "VALUES (%s, ST_GeomFromText(%s, 4326), 'actual')",
                        (flight_id, route_wkt)
                    )

                    route_rows = [
                        (flight_id, seq, r["timestamp"], r["longitude"], r["latitude"],
                         r["altitude"], r["altitude"])
                        for seq, r in enumerate(records)
                    ]
                    cursor.executemany(
                        "INSERT INTO arctic.route_points "
                        "(flight_id, sequence_no, recorded_at, position, altitude_m) "
                        "VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s, %s), 4326), %s)",
                        route_rows
                    )

                    raw_rows = []
                    sensor_rows = []
                    for record in records:
                        payload = record["payload"]
                        timestamp = record["timestamp"]
                        lon, lat = record["longitude"], record["latitude"]
                        raw_rows.append((flight_id, timestamp, record["filename"], Json(payload)))

                        for field, sensor_id in sensor_ids.items():
                            value = payload.get(field)
                            if value is None:
                                continue
                            if field == "isInMission":
                                value = 1 if value else 0
                            sensor_rows.append((
                                flight_id, sensor_id, timestamp, float(value), lon, lat
                            ))

                    cursor.executemany(
                        "INSERT INTO arctic.flight_telemetry_raw "
                        "(flight_id, recorded_at, source_file, payload) VALUES (%s, %s, %s, %s)",
                        raw_rows
                    )
                    cursor.executemany(
                        "INSERT INTO arctic.flight_sensor_data "
                        "(flight_id, sensor_id, measured_at, value, position) "
                        "VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                        sensor_rows
                    )

                    results.append({
                        "flight_code": code, "flight_id": flight_id, "uav_id": uav_id,
                        "points": len(records), "sensor_measurements": len(sensor_rows),
                        "raw_messages": len(raw_rows), "status": status,
                    })

        return results
