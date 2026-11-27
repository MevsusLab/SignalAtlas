from datetime import datetime

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHeaderView, QLabel,
                             QTableWidget, QTableWidgetItem, QVBoxLayout)

from motor_engine import TAPPING_HANDS


_METRICS = {
    'tap_frequency': ('Темп, Гц', '.2f'),
    'mean_amplitude': ('Средняя амплитуда, норм. ед.', '.2f'),
    'amplitude_decrement': ('Изменение амплитуды, %', '+.1f'),
    'rhythm_cv': ('Вариабельность интервалов, %', '.1f'),
    'long_intervals': ('Число интервалов ≥1 с', 'd'),
}


class TappingReviewDialog(QDialog):
    def __init__(self, patient_label, visits, parent=None):
        super().__init__(parent)
        self.visits = visits
        self.setWindowTitle('Динамика таппинга')
        self.resize(990, 700)
        layout = QVBoxLayout(self)
        heading = QLabel(f'{patient_label}  ·  Двусторонний таппинг')
        heading.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(heading)
        legend = QLabel('10 полных циклов на руку. Исследовательские измерения для просмотра неврологом.')
        legend.setWordWrap(True)
        layout.addWidget(legend)
        self.metric = QComboBox()
        for key, (label, _) in _METRICS.items():
            self.metric.addItem(label, key)
        layout.addWidget(self.metric)
        self.canvas = FigureCanvasQTAgg(Figure(layout='constrained'))
        self.axes = self.canvas.figure.add_subplot()
        layout.addWidget(self.canvas, 3)

        self.table = QTableWidget(len(visits) * 2, 8)
        self.table.setHorizontalHeaderLabels([
            'Замер', 'Дата записи', 'Рука', 'Темп, Гц', 'Ампл., норм.', 'Δ ампл., %', 'CV, %', 'Интервалы ≥1 с',
        ])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        for index, visit in enumerate(visits):
            for offset, (side, label) in enumerate(TAPPING_HANDS.items()):
                result = visit['hands'][side]
                recorded = datetime.fromisoformat(result['recorded_at'])
                values = [str(index + 1), recorded.strftime('%d.%m.%Y %H:%M'), label]
                values.extend(format(result[key], spec) for key, (_, spec) in _METRICS.items())
                for column, value in enumerate(values):
                    self.table.setItem(index * 2 + offset, column, QTableWidgetItem(value))
        layout.addWidget(self.table, 2)

        self.detail = QLabel()
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.metric.currentIndexChanged.connect(self._plot)
        self.table.currentCellChanged.connect(self._show_detail)
        self._plot()
        if visits:
            self.table.selectRow(len(visits) * 2 - 2)
        else:
            self.detail.setText('Сохранённых двусторонних проб пока нет.')

    def _plot(self):
        self.axes.clear()
        key = self.metric.currentData()
        self.axes.set_ylabel(_METRICS[key][0])
        self.axes.set_xlabel('Номер замера')
        self.axes.grid(axis='y', alpha=.25)
        if self.visits:
            visits = range(1, len(self.visits) + 1)
            for side, color, marker in (('Left', '#2563EB', 'o'), ('Right', '#A14F08', 's')):
                values = [visit['hands'][side][key] for visit in self.visits]
                self.axes.plot(visits, values, marker=marker, color=color, label=TAPPING_HANDS[side])
            self.axes.xaxis.get_major_locator().set_params(integer=True)
            self.axes.legend(loc='best')
        self.canvas.draw_idle()

    def _show_detail(self, row, _column, *_previous):
        if row < 0:
            return
        visit = self.visits[row // 2]
        hand = visit['hands'][tuple(TAPPING_HANDS)[row % 2]]
        medication = visit['medication_minutes']
        medication_text = 'не указано' if medication is None else f'{medication} мин'
        warning = ' '.join(hand['warnings']) or 'Предупреждений захвата нет.'
        self.detail.setText(
            f'Качество: {hand["samples"]} кадров, {hand["rate"]:.1f} кадр/с, '
            f'кисть в {hand["coverage"]:.1%} кадров, сторона подтверждена в {hand["hand_coverage"]:.1%} кадров с кистью, '
            f'макс. интервал трекинга {hand["max_gap"] * 1000:.0f} мс.\n'
            f'Самый длинный интервал между пиками: {hand["max_interval"]:.2f} с. '
            f'С последнего приёма на начало пробы: {medication_text}.\n{warning}'
        )
