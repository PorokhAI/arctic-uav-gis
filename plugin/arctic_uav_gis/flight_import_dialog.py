"""Диалог импорта JSON-телеметрии БПЛА."""
import os

from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QLabel, QFileDialog, QMessageBox, QDialogButtonBox
)

from .flight_importer import FlightTelemetryImporter


class FlightImportDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.importer = FlightTelemetryImporter(db)
        self.loaded_flights = None
        self.setWindowTitle("Импорт телеметрии БПЛА")
        self.setMinimumWidth(620)

        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "Выберите родительский каталог, внутри которого находятся "
            "flightplan_drone1 и flightplan_drone2.", self
        ))

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(self)
        self.path_edit.setPlaceholderText("Каталог с двумя папками телеметрии")
        browse = QPushButton("Обзор…", self)
        browse.clicked.connect(self.browse_directory)
        path_row.addWidget(self.path_edit)
        path_row.addWidget(browse)
        root.addLayout(path_row)

        self.summary_label = QLabel(
            "Исходные JSON-сообщения сохраняются целиком в JSONB. "
            "Проверка не изменяет базу данных.", self
        )
        self.summary_label.setWordWrap(True)
        root.addWidget(self.summary_label)

        self.preview_button = QPushButton("Проверить данные", self)
        self.preview_button.clicked.connect(self.preview)
        root.addWidget(self.preview_button)

        self.import_button = QPushButton("Импортировать оба полёта", self)
        self.import_button.setEnabled(False)
        self.import_button.clicked.connect(self.import_data)
        root.addWidget(self.import_button)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        close.rejected.connect(self.reject)
        root.addWidget(close)

    def browse_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Выберите каталог с двумя папками телеметрии",
            self.path_edit.text().strip() or os.path.expanduser("~")
        )
        if directory:
            self.path_edit.setText(directory)
            self.loaded_flights = None
            self.import_button.setEnabled(False)

    def preview(self):
        try:
            directory = self.path_edit.text().strip()
            if not directory:
                raise ValueError("Сначала выберите родительский каталог.")
            self.loaded_flights = self.importer.load_flights(directory)
            lines = ["Проверка пройдена. Будут импортированы:"]
            for flight in self.loaded_flights:
                records = flight["records"]
                final_mission = records[-1]["payload"].get("isInMission")
                status = "in_progress" if final_mission is not False else "completed"
                lines.append(
                    "{}: {} точек; {} — {}; статус: {}".format(
                        flight["drone_id"], len(records),
                        records[0]["timestamp"].isoformat(),
                        records[-1]["timestamp"].isoformat(), status
                    )
                )
            lines.append("Импорт будет выполнен одной транзакцией.")
            self.summary_label.setText("\n".join(lines))
            self.import_button.setEnabled(True)
        except Exception as exc:
            self.loaded_flights = None
            self.import_button.setEnabled(False)
            QMessageBox.critical(self, "Ошибка проверки телеметрии", str(exc))

    def import_data(self):
        if self.loaded_flights is None:
            self.preview()
            if self.loaded_flights is None:
                return

        answer = QMessageBox.question(
            self, "Подтверждение импорта",
            "Импортировать оба набора телеметрии? Если один полёт уже существует "
            "или произойдёт ошибка, вся транзакция будет отменена.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            results = self.importer.import_flights(self.loaded_flights)
            lines = ["Импорт завершён:"]
            for item in results:
                lines.append(
                    "{}: flight_id={}, точек={}, измерений={}, исходных сообщений={}, статус={}".format(
                        item["flight_code"], item["flight_id"], item["points"],
                        item["sensor_measurements"], item["raw_messages"], item["status"]
                    )
                )
            QMessageBox.information(self, "Импорт телеметрии завершён", "\n".join(lines))
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта телеметрии", str(exc))
