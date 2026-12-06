"""Сторінка створення профілю туриста: форма параметрів + сітка чіпсів-тегів.

ProfilePage будує перший екран застосунку (на фоновому фото з View/images) і при
кнопці "Apply profile and proceed to city selection →" емітить сигнал
``profileSubmitted`` зі словником параметрів профілю. Валідацію, застосування
профілю до ядра та перемикання екранів координує MainWindow (main_window.py).
"""

import os

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import *

from styles import BackgroundPage, TagChipStyle
from travel_client import appBaseDir
from ui_config import AllInterestKeys, DefaultInterests, InterestCategories

# Задник сторінки створення профілю туриста — фото з View/images
_ViewDir = appBaseDir()
ProfileBgImage = os.path.normpath(
    os.path.join(_ViewDir, "images", "istockphoto-1477997501-1024x1024.jpg")
)
if not os.path.exists(ProfileBgImage):
    # фолбек на колишнє розміщення в корені репозиторію
    _legacy = os.path.normpath(
        os.path.join(_ViewDir, "..", "..", "istockphoto-1477997501-1024x1024.jpg")
    )
    if os.path.exists(_legacy):
        ProfileBgImage = _legacy


class ProfilePage(BackgroundPage):
    """Перший екран: форма профілю туриста та вибір тегів інтересів (чіпси)."""

    # dict із полями: name, budget, budgetModeTotal, days, hoursPerDay, hasCar, tags
    profileSubmitted = pyqtSignal(dict)
    loadPlanRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(ProfileBgImage, parent)
        self.tagButtons = {}
        self._buildUi()

    # ---------- хелпери UI ----------
    @staticmethod
    def _spin(cls, mn, mx, val, suffix=""):
        s = cls()
        s.setRange(mn, mx)
        s.setValue(val)
        if suffix:
            s.setSuffix(suffix)
        return s

    @staticmethod
    def _btn(text, slot):
        b = QPushButton(text)
        b.clicked.connect(slot)
        return b

    @staticmethod
    def _combo(items, slot=None):
        c = QComboBox()
        c.addItems(items)
        if slot:
            c.currentIndexChanged.connect(slot)
        return c

    @staticmethod
    def _label(text="", wrap=False, gray=False):
        l = QLabel(text)
        if wrap:
            l.setWordWrap(True)
        if gray:
            l.setStyleSheet("color: #5b6b8c;")
        return l

    @staticmethod
    def _group(title, layout_cls=QVBoxLayout):
        g = QGroupBox(title)
        layout_cls(g)
        return g

    def _buildUi(self):
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget { background: transparent; border: none; }"
        )
        inner = QWidget()
        inner.setObjectName("profileCard")
        inner.setMaximumWidth(1000)
        inner.setStyleSheet(
            "#profileCard { background-color: rgba(255, 255, 255, 0.92); border-radius: 14px; }"
        )
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(20, 20, 20, 20)
        scroll.setWidget(inner)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(scroll, 3)
        row.addStretch(1)
        outer.addLayout(row, 1)

        gb = self._group("Tourist Profile", QFormLayout)
        form = gb.layout()
        self.editName = QLineEdit("Tourist")
        form.addRow("Name:", self.editName)
        self.spinBudget = self._spin(QDoubleSpinBox, 0, 10_000_000, 20, " €")
        form.addRow("Budget:", self.spinBudget)
        self.comboBudgetMode = self._combo(["on day", "for the whole trip"])
        form.addRow("Budget mode:", self.comboBudgetMode)
        self.spinDays = self._spin(QSpinBox, 1, 30, 2)
        form.addRow("Trip duration (days):", self.spinDays)
        self.spinTime = self._spin(QDoubleSpinBox, 1, 24, 8, " h")
        form.addRow("Hours per day:", self.spinTime)
        self.chkHasCar = QCheckBox("Has a car")
        self.chkHasCar.setChecked(False)
        form.addRow("Transport:", self.chkHasCar)
        lay.addWidget(gb)

        gbTags = self._group("Interests (tags)")
        tagsLay = gbTags.layout()
        for catTitle, items in InterestCategories:
            catBox = self._group(catTitle, QGridLayout)
            grid = catBox.layout()
            for i, (key, label) in enumerate(items):
                chip = QPushButton(label)
                chip.setCheckable(True)
                chip.setChecked(key in DefaultInterests)
                chip.setStyleSheet(TagChipStyle)
                chip.setToolTip(key)
                chip.toggled.connect(self.onTagToggled)
                self.tagButtons[key] = chip
                grid.addWidget(chip, i // 3, i % 3)
            tagsLay.addWidget(catBox)
        tagsLay.addWidget(self._label("Selected tag keys:"))
        self.lblSelectedTags = self._label("", wrap=True, gray=True)
        tagsLay.addWidget(self.lblSelectedTags)
        self._updateSelectedTagsLabel()
        lay.addWidget(gbTags)

        btnRow = QHBoxLayout()
        btnRow.addStretch(1)
        self.btnLoadPlan = self._btn("Load plan", self.onLoadPlan)
        btnRow.addWidget(self.btnLoadPlan)
        self.btnContinue = self._btn(
            "Apply profile and proceed to city selection →", self.onContinue
        )
        btnRow.addWidget(self.btnContinue)
        lay.addLayout(btnRow)
        lay.addStretch(1)

    # ---------- профіль ----------
    def selectedTags(self):
        return [
            k for k in AllInterestKeys if k in self.tagButtons and self.tagButtons[k].isChecked()
        ]

    def _updateSelectedTagsLabel(self):
        tags = self.selectedTags()
        self.lblSelectedTags.setText(", ".join(tags) if tags else "—")

    def onTagToggled(self, _checked):
        self._updateSelectedTagsLabel()

    def profileParams(self):
        """Зібрати параметри профілю з віджетів у dict для сигналу profileSubmitted."""
        return {
            "name": self.editName.text(),
            "budget": self.spinBudget.value(),
            "budgetModeTotal": self.comboBudgetMode.currentIndex() == 1,
            "days": self.spinDays.value(),
            "hoursPerDay": self.spinTime.value(),
            "hasCar": self.chkHasCar.isChecked(),
            "tags": self.selectedTags(),
        }

    def onContinue(self):
        self.profileSubmitted.emit(self.profileParams())

    def onLoadPlan(self):
        self.loadPlanRequested.emit()
