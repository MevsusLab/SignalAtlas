# карточки модулей для дашборда

from pathlib import Path

from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea,
                            QSizePolicy, QVBoxLayout, QWidget)


modules_catalog = (
    ('tremor', 'ТРЕМОР', 1, 'Анализ спектра и частоты покоя 1-12 Гц через FFT/PSD'),
    ('facial', 'НЕЙРОМИМИКА', 2, 'Экспресс-скрининг асимметрии лица и пареза по протоколу FAST'),
    ('voice', 'ГОЛОС', 5, 'Акустический анализ устойчивой фонации: F0, Jitter, Shimmer, HNR'),
    ('motor', 'МОТОРИКА', 6, 'Кинематика пальцевого таппинга, частота и декремент амплитуды'),
    ('gaze', 'АЙТРЕКИНГ', 4, 'Бесконтактная ассистивная клавиатура по фиксации взгляда (Dwell 900 мс)'),
    ('pulse', 'ПУЛЬС (rPPG)', 3, 'Бесконтактная детекция ЧСС по микропульсациям кожи лица (45-180 BPM)'),
)
MODULES = modules_catalog
PREVIEW_ASSETS = Path(__file__).resolve().parent / "assets" / "module-previews"


class ModulePreview(QWidget):
    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.illustration = QSvgRenderer(str(PREVIEW_ASSETS / f"{kind}.svg"), self)
        self.setFixedHeight(76)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor('#F8FAFC'))
        painter.setPen(QPen(QColor('#E2E8F0'), 1))
        painter.drawRoundedRect(QRectF(.5, .5, self.width() - 1, self.height() - 1), 6, 6)
        size = self.illustration.defaultSize()
        if size.isEmpty() or self.width() <= 18:
            return
        scale = min((self.width() - 18) / size.width(), (self.height() - 14) / size.height())
        width, height = size.width() * scale, size.height() * scale
        bounds = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
        self.illustration.render(painter, bounds)


class ModuleCard(QFrame):
    activated = pyqtSignal(int)

    def __init__(self, kind, title, module_index, description, parent=None):
        super().__init__(parent)
        self.module_index = module_index
        self._pressed = False
        self.setObjectName('modulePreviewCard')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('Открыть модуль ' + title)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet('''
            QFrame#modulePreviewCard { background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; }
            QFrame#modulePreviewCard:hover { background: #FAFCFF; border-color: #93B9EE; }
            QFrame#modulePreviewCard:focus { border-color: #2563EB; }
            QFrame#modulePreviewCard QLabel#moduleArrow { color: #64748B; }
            QFrame#modulePreviewCard:hover QLabel#moduleArrow,
            QFrame#modulePreviewCard:focus QLabel#moduleArrow { color: #1D4ED8; }
            QFrame#modulePreviewCard QLabel { background: transparent; border: none; border-radius: 0px; }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        header = QHBoxLayout()
        header.setSpacing(6)
        self.title = QLabel(title)
        self.title.setFont(QFont('Segoe UI', 9, QFont.Weight.Bold))
        self.title.setStyleSheet('color: #0F172A;')
        header.addWidget(self.title, 1)
        arrow = QLabel('›')
        arrow.setObjectName('moduleArrow')
        arrow.setFont(self.title.font())
        header.addWidget(arrow)
        layout.addLayout(header)
        self.preview = ModulePreview(kind)
        layout.addWidget(self.preview)
        self.description = QLabel(description)
        self.description.setFont(QFont('Segoe UI', 8))
        self.description.setStyleSheet('color: #475569;')
        self.description.setWordWrap(True)
        self.description.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.description)
        for child in (self.title, arrow, self.description):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setToolTip('Открыть модуль «' + title + '». Иллюстрация интерфейса, не результат измерения.')

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        activate = (self._pressed and event.button() == Qt.MouseButton.LeftButton
                    and self.rect().contains(event.position().toPoint()))
        self._pressed = False
        if activate:
            self.activated.emit(self.module_index)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            if not event.isAutoRepeat():
                self.activated.emit(self.module_index)
            event.accept()
        else:
            super().keyPressEvent(event)


class DashboardCatalog(QScrollArea):
    module_requested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('dashboardCatalog')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumSize(0, 0)
        self.setStyleSheet('''
            QScrollArea#dashboardCatalog { background: #FFFFFF; border: none; border-radius: 0px; }
            QScrollBar:vertical { background: #F8FAFC; width: 8px; margin: 0px; }
            QScrollBar::handle:vertical { background: #CBD5E1; min-height: 24px; border-radius: 4px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #F8FAFC; }
        ''')
        body = QWidget()
        body.setStyleSheet('background: #FFFFFF;')
        columns = QHBoxLayout(body)
        columns.setContentsMargins(1, 0, 8, 1)
        columns.setSpacing(12)
        self.cards = []
        for title, modules, stretch in (
            ('ИССЛЕДОВАТЕЛЬСКИЕ МОДУЛИ', MODULES[:4], 2),
            ('ВСПОМОГАТЕЛЬНЫЕ И МОНИТОРИНГОВЫЕ МОДУЛИ', MODULES[4:], 1),
        ):
            section = QWidget()
            section.setMinimumWidth(0)
            section.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            layout = QVBoxLayout(section)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            heading = QLabel(title)
            heading.setFont(QFont('Segoe UI', 9, QFont.Weight.Bold))
            heading.setWordWrap(True)
            heading.setFixedHeight(32)
            heading.setStyleSheet('color: #1E293B; border: none;')
            layout.addWidget(heading)
            grid = QGridLayout()
            grid.setSpacing(10)
            for i, args in enumerate(modules):
                card = ModuleCard(*args)
                card.activated.connect(self.module_requested)
                grid.addWidget(card, i // 2 if stretch == 2 else i, i % 2 if stretch == 2 else 0)
                self.cards.append(card)
            if stretch == 2:
                grid.setColumnStretch(0, 1)
                grid.setColumnStretch(1, 1)
            else:
                grid.setColumnStretch(0, 1)
            layout.addLayout(grid)
            layout.addStretch()
            columns.addWidget(section, stretch)
        self.setWidget(body)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # подгоняем высоту под разрешение экрана
        height = 174 if self.viewport().width() < 1250 else 158
        for card in self.cards:
            card.setFixedHeight(height)
