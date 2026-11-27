from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QImage, QPixmap, QTextCursor
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from aac_speech import SpeechWorker
from sign_capture import SignCaptureWorker
from sign_engine import SignStabilizer, assets_present


class SignPage(QWidget):
    capture_finished = pyqtSignal()

    def __init__(self, status_bar):
        super().__init__()
        self.status_bar = status_bar
        self.worker = None
        self.speech = SpeechWorker()
        self.closing = self.stopping = self.installing = self.repair_model = False
        self.camera_live = False
        self.candidate = None
        self.frame = QPixmap()
        self.stabilizer = SignStabilizer()
        self.setStyleSheet('''
            QLabel { color: #0F172A; }
            QFrame#signReading { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 6px; }
            QPushButton { background: #FFFFFF; color: #0F172A; border: 1px solid #CBD5E1;
                          min-height: 34px; padding: 0 12px; border-radius: 5px; }
            QPushButton:hover, QPushButton:focus { border-color: #2563EB; }
            QPushButton[primary="true"] { background: #184DCC; color: #FFFFFF; border-color: #184DCC; }
            QPushButton[primary="true"]:hover, QPushButton[primary="true"]:focus { background: #1E40AF; }
            QPushButton:disabled, QPushButton[primary="true"]:disabled {
                background: #F1F5F9; color: #64748B; border: 1px solid #E2E8F0; }
            QPlainTextEdit { color: #0F172A; background: #FFFFFF; border: 1px solid #CBD5E1;
                             border-radius: 5px; padding: 9px; }
            QPlainTextEdit:focus { border-color: #2563EB; }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        title = QLabel('Распознавание жестов РЖЯ')
        title.setFont(QFont('Segoe UI', 16, QFont.Weight.DemiBold))
        layout.addWidget(title)
        instructions = QLabel(
            'Расположите лицо, плечи и обе руки в кадре. Покажите один жест, сделайте короткую паузу '
            'и проверьте подсказку перед добавлением в текст.'
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        columns = QHBoxLayout()
        columns.setSpacing(12)
        capture = QVBoxLayout()
        self.video = QLabel('Камера выключена')
        self.video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.video.setStyleSheet('background: #0F172A; color: #CBD5E1; border-radius: 6px;')
        capture.addWidget(self.video, 1)
        controls = QHBoxLayout()
        self.start = QPushButton('Включить камеру')
        self.start.setProperty('primary', True)
        self.start.clicked.connect(lambda: self._start(False))
        self.stop = QPushButton('Остановить')
        self.stop.clicked.connect(self.stop_capture)
        self.install = QPushButton('Загрузить модель · 39 МБ')
        self.install.clicked.connect(lambda: self._start(True))
        for button in (self.start, self.stop, self.install):
            controls.addWidget(button)
        capture.addLayout(controls)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setStyleSheet('color: #334155;')
        capture.addWidget(self.status)
        columns.addLayout(capture, 3)

        reading = QVBoxLayout()
        suggestion = QFrame(objectName='signReading')
        suggestion_layout = QVBoxLayout(suggestion)
        suggestion_heading = QLabel('Вариант распознавания')
        suggestion_heading.setFont(QFont('Segoe UI', 10, QFont.Weight.DemiBold))
        suggestion_layout.addWidget(suggestion_heading)
        self.word = QLabel()
        self.word.setTextFormat(Qt.TextFormat.PlainText)
        self.word.setWordWrap(True)
        self.word.setFont(QFont('Segoe UI', 22, QFont.Weight.DemiBold))
        suggestion_layout.addWidget(self.word)
        self.score = QLabel()
        self.score.setStyleSheet('color: #475569;')
        suggestion_layout.addWidget(self.score)
        self.add_word = QPushButton('Добавить в текст')
        self.add_word.setProperty('primary', True)
        self.add_word.clicked.connect(self._accept_word)
        suggestion_layout.addWidget(self.add_word)
        reading.addWidget(suggestion)

        text_label = QLabel('Текст сообщения')
        text_label.setFont(QFont('Segoe UI', 10, QFont.Weight.DemiBold))
        reading.addWidget(text_label)
        self.message = QPlainTextEdit()
        self.message.setFont(QFont('Segoe UI', 13))
        self.message.setPlaceholderText('Добавьте распознанный жест или введите текст вручную.')
        text_label.setBuddy(self.message)
        reading.addWidget(self.message, 1)
        actions = QHBoxLayout()
        self.copy = QPushButton('Копировать')
        self.copy.clicked.connect(self._copy_text)
        self.speak = QPushButton('Озвучить')
        self.speak.clicked.connect(self._speak)
        self.clear = QPushButton('Очистить')
        self.clear.clicked.connect(self._clear_text)
        for button in (self.copy, self.speak, self.clear):
            actions.addWidget(button)
        reading.addLayout(actions)
        self.speech_status = QLabel()
        self.speech_status.setTextFormat(Qt.TextFormat.PlainText)
        self.speech_status.setWordWrap(True)
        self.speech_status.setStyleSheet('color: #334155;')
        reading.addWidget(self.speech_status)
        note = QLabel('Easy_sign · отдельные жесты · обработка на этом компьютере')
        note.setWordWrap(True)
        note.setStyleSheet('color: #475569;')
        reading.addWidget(note)
        columns.addLayout(reading, 2)
        layout.addLayout(columns, 1)
        self.message.textChanged.connect(self._update_text_buttons)
        self._set_candidate(None)
        self._update_text_buttons()
        self._update_camera_buttons()
        self.status.setText('Модель готова. Включите камеру.' if assets_present()
                            else 'Для первого запуска загрузите модель Easy_sign.')
        self.timer = QTimer(self)
        self.timer.setInterval(55)
        self.timer.timeout.connect(self._poll)

        self.speech_timer = QTimer(self)
        self.speech_timer.setInterval(200)
        self.speech_timer.timeout.connect(self._poll_speech)

    def _update_camera_buttons(self):
        idle = self.worker is None and not self.closing
        installed = assets_present()
        self.start.setEnabled(idle and installed and not self.repair_model)
        self.install.setVisible(not installed or self.repair_model or self.installing)
        self.install.setEnabled(idle)
        self.stop.setEnabled(not idle and self.worker is not None and not self.stopping and not self.closing)

    def _update_text_buttons(self):
        has_text = bool(self.message.toPlainText().strip()) and not self.closing
        for button in (self.copy, self.speak, self.clear):
            button.setEnabled(has_text)

    def _start(self, install):
        if self.worker is not None or self.closing:
            return
        self.stopping = self.camera_live = False
        self.installing = install
        self.stabilizer = SignStabilizer()
        self._set_candidate(None)
        self.status.setText('Подготовка загрузки…' if install else 'Запуск распознавания…')
        self.worker = SignCaptureWorker(install_only=install, parent=self)
        self.worker.status.connect(self._show_worker_status)
        self.worker.finished.connect(self._finished)
        self._update_camera_buttons()
        self.timer.start()
        self.worker.start()

    def _show_worker_status(self, message):
        if not self.stopping and not self.closing:
            self.status.setText(message)

    def stop_capture(self):
        if self.worker is not None and not self.stopping:
            self.stopping = True
            self.status.setText('Остановка…')
            self.worker.requestInterruption()
            self._update_camera_buttons()

    def _poll(self):
        if self.worker is None or self.stopping or self.closing:
            return
        latest, predictions = self.worker.take_pending()
        if latest is not None:
            rgb = latest['image']
            image = QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888)
            self.frame = QPixmap.fromImage(image)
            self._scale_frame()
            if not self.camera_live:
                self.camera_live = True
                self.status_bar.update_badge('CAM', 'ACTIVE', '#16A34A')
            if latest['low_fps']:
                self.status.setText('Камера передаёт кадры слишком медленно для распознавания.')
            elif latest['ready']:
                self.status.setText('Камера включена. Покажите жест и сделайте паузу.')
            else:
                self.status.setText('Собираем кадры для первого распознавания…')
        for guess in predictions:
            candidate = self.stabilizer.update(*guess)
            if candidate is not None:
                self._set_candidate(candidate)

    def _scale_frame(self):
        if not self.frame.isNull():
            self.video.setPixmap(self.frame.scaled(self.video.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scale_frame()

    def _finished(self):
        worker = self.worker
        self._poll()
        self.timer.stop()
        self.worker = None
        self.frame = QPixmap()
        self.video.setText('Камера выключена')
        if self.camera_live:
            self.status_bar.update_badge('CAM', 'STANDBY', '#94A3B8')
        if worker.error and not self.stopping:
            self.status.setText(worker.error)
            self.repair_model = 'файлы модели' in worker.error.lower()
        elif worker.reason == 'installed':
            self.repair_model = False
            self.status.setText('Модель готова. Включите камеру.')
        else:
            self.status.setText('Камера выключена.' if not self.installing else 'Загрузка остановлена.')
        self.installing = self.stopping = self.camera_live = False
        worker.deleteLater()
        self._update_camera_buttons()
        self.capture_finished.emit()

    def _set_candidate(self, candidate):
        self.candidate = candidate
        self.add_word.setEnabled(candidate is not None and not self.closing)
        self.word.setText(candidate[0] if candidate else '—')
        self.score.setText(f'Оценка модели: {candidate[1]:.0%}' if candidate else '')

    def _accept_word(self):
        if self.candidate is None:
            return
        previous = self.message.toPlainText()
        self.message.moveCursor(QTextCursor.MoveOperation.End)
        self.message.insertPlainText((' ' if previous and not previous[-1].isspace() else '') + self.candidate[0])
        self._set_candidate(None)

    def _copy_text(self):
        QApplication.clipboard().setText(self.message.toPlainText())
        self.speech_status.setText('Текст скопирован.')

    def _speak(self):
        self.speech_status.clear()
        self.speech.speak(self.message.toPlainText())
        self.speech_timer.start()

    def _poll_speech(self):
        errors = self.speech.take_errors()
        if errors:
            self.speech_status.setText(errors[-1])

    def _clear_text(self):
        self.speech.cancel()
        self.message.clear()
        self.speech_status.clear()

    def cleanup(self):
        self.closing = True
        self.stop_capture()
        self.speech_timer.stop()
        self.speech.close()
        self._set_candidate(None)
        self._update_text_buttons()
        self._update_camera_buttons()
        return self.worker is None
