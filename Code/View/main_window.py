"""Головне вікно TravelSystem (PyQt6). Двоетапний flow: профіль туриста → планувальник.
БД travel_db.json автозавантажується при старті — за кулісами, без кнопок вибору файлу."""

import os
import json
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import *

from formatters import fmt_transport, item
from profile_page import ProfilePage
from styles import AppStyleSheet  # reexport for app.py: from main_window import AppStyleSheet
from travel_client import TravelClient, appBaseDir
from ui_config import (
    CatalogColumns,
    CatalogNumeric,
    CatalogSearchColumns,
    HotelMarkers,
    PlanColumns,
    SortAscending,
    SortColumnMap,
    SortOptions,
)

DefaultDb = os.path.normpath(
    os.path.join(appBaseDir(), "..", "DataBase", "travel_db.json")
)
PlansDir = os.path.normpath(
    os.path.join(appBaseDir(), "..", "DataBase", "Plans")
)

class MainWindow(QMainWindow):
    def __init__(self, dbPath=None):
        super().__init__()
        self.setWindowTitle("TravelSystem — Personalized Travel Planner")
        self.resize(1920, 1080)
        self.setStyleSheet(AppStyleSheet)
        self.client = None
        self.cities = []
        self.lastPlan = None
        self._searchText = ""
        self.dbPath = os.path.normpath(dbPath) if dbPath else DefaultDb
        self._buildUi()
        self._connectClient()
        self._autoLoadDb()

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
        self.stack = QStackedWidget(self)
        self.setCentralWidget(self.stack)
        self.profilePage = ProfilePage()
        self.profilePage.profileSubmitted.connect(self.onProfileSubmitted)
        self.profilePage.loadPlanRequested.connect(self.onLoadPlan)
        self.stack.addWidget(self.profilePage)
        self.stack.addWidget(self._buildPlannerPage())
        self.stack.setCurrentIndex(0)

    def onProfileSubmitted(self, params):
        if not self._requireClient():
            return
        if not params["name"].strip():
            self._showError("Profile not filled", "Input your name")
            return
        if not params["tags"]:
            self._showError("Profile not filled", "Chose tags, min one required")
            return
        try:
            self._applyProfile(params)
        except Exception as e:
            self._showError("Profile error", str(e))
            return
        self.stack.setCurrentIndex(1)
        if self.cities:
            self.comboCity.setCurrentIndex(0)
            self.onCityChanged(0)
        p = self.client.getProfile()
        carNote = "has a car (direct drives)" if p.get("hasCar") else "no car (walk/bike/transit)"
        self.statusBar().showMessage(
            f"Profile applied: {p.get('name')}, tags: {', '.join(p.get('interests', []))}, {carNote}. Chosen city: {self.comboCity.currentText()}."
        )

    def _buildPlannerPage(self):
        page = QWidget()
        QHBoxLayout(page)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        page.layout().addWidget(self.splitter)
        self.splitter.addWidget(self._buildLeftPanel())
        self.tabs = QTabWidget()
        self.splitter.addWidget(self.tabs)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        return page

    def _buildLeftPanel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(600)
        scroll.setStyleSheet(
            "QScrollArea, QScrollArea > QWidget { background: #ffffff; border: none; }"
        )
        left = QWidget()
        lay = QVBoxLayout(left)
        scroll.setWidget(left)

        self.lblDbInfo = self._label("Database: loading automatically...", wrap=True, gray=True)
        lay.addWidget(self.lblDbInfo)
        lay.addWidget(self._btn("← Edit tourist profile", self.onBackToProfile))

        gbCity = self._group("1. City")
        self.comboCity = self._combo([], self.onCityChanged)
        gbCity.layout().addWidget(self.comboCity)
        self.lblCityDesc = self._label("", wrap=True)
        gbCity.layout().addWidget(self.lblCityDesc)
        lay.addWidget(gbCity)

        gbHotel = self._group("2. Hotel (daily start and finish)")
        self.comboHotel = self._combo([], self.onHotelChanged)
        gbHotel.layout().addWidget(self.comboHotel)
        self.lblHotelHint = self._label("", wrap=True, gray=True)
        gbHotel.layout().addWidget(self.lblHotelHint)
        lay.addWidget(gbHotel)

        gbAct = self._group("3. Actions")
        act = gbAct.layout()
        act.addWidget(self._btn("Catalog of the selected city", self.onShowCatalog))
        act.addWidget(self._btn("Filter by tourist parameters", self.onFilter))
        act.addWidget(self._btn("Sort by relevance", self.onSorted))
        act.addWidget(self._btn("Generate personalized plan", self.onGenerate))
        lay.addWidget(gbAct)
        lay.addStretch(1)
        return scroll

    def _buildTabs(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        tools = QHBoxLayout()
        self.editSearch = QLineEdit()
        self.editSearch.setPlaceholderText("Search by name / tags / details...")
        self.editSearch.textChanged.connect(self.onSearchChanged)
        tools.addWidget(self.editSearch)
        tools.addWidget(QLabel("Sort:"))
        self.comboSort = self._combo(SortOptions, self.onSortChanged)
        tools.addWidget(self.comboSort)
        tools.addWidget(self._btn("Refresh", self.onShowCatalog))
        lay.addLayout(tools)
        self.tableCatalog = QTableWidget(0, len(CatalogColumns))
        self.tableCatalog.setHorizontalHeaderLabels(CatalogColumns)
        self.tableCatalog.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tableCatalog.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tableCatalog.setSortingEnabled(True)
        hdr = self.tableCatalog.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hdr.setStretchLastSection(True)
        lay.addWidget(self.tableCatalog)
        self.lblCatalogInfo = QLabel("")
        lay.addWidget(self.lblCatalogInfo)
        self.tabs.addTab(tab, "City Catalog")

        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.treePlan = QTreeWidget()
        self.treePlan.setHeaderLabels(PlanColumns)
        h = self.treePlan.header()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.treePlan)
        self.tabs.addTab(tab, "Travel Plan")

        tab = QWidget()
        lay = QVBoxLayout(tab)
        btnRow = QHBoxLayout()
        btnRow.addWidget(self._btn("Save plan", self.onSavePlan))
        btnRow.addWidget(self._btn("Load plan", self.onLoadPlan))
        btnRow.addStretch(1)
        lay.addLayout(btnRow)
        self.lblMetrics = self._label("Plan not generated yet", wrap=True)
        lay.addWidget(self.lblMetrics)
        self.txtSummary = QTextEdit()
        self.txtSummary.setReadOnly(True)
        lay.addWidget(self.txtSummary)
        self.tabs.addTab(tab, "Metrics & Summary")

    # ---------- клієнт ----------
    def _connectClient(self):
        try:
            self.client = TravelClient()
        except OSError as e:  # FileNotFoundError + PyInstallerImportError(підклас OSError): dll знайдено, але не вантажиться (напр. немає залежностей)
            self.client = None
            QMessageBox.critical(self, "Core library missing", str(e))
            self.statusBar().showMessage(str(e))
            return False
        return True

    def _requireClient(self):
        return self.client is not None or self._connectClient()

    # ---------- допоміжні ----------
    @staticmethod
    def _comboId(combo):
        d = combo.currentData()
        return int(d) if d is not None else -1

    def _currentCityId(self):
        return self._comboId(self.comboCity)

    def _currentHotelId(self):
        return self._comboId(self.comboHotel)

    @staticmethod
    def _isHotel(dest):
        text = f"{dest.get('type', '')} {dest.get('name', '')}".lower()
        tags = {str(t).lower() for t in dest.get("tags", [])}
        return bool(tags & HotelMarkers) or any(
            marker in text for marker in ("hotel", "hostel", "готель")
        )

    def _selectedTags(self):
        return self.profilePage.selectedTags()

    def _applyProfile(self, params=None):
        if params is None:
            params = self.profilePage.profileParams()
        self.client.setTourist(
            params["name"].strip() or "Tourist",
            params["budget"],
            params["budgetModeTotal"],
            params["days"],
            params["hoursPerDay"],
            params["tags"],
            cityId=self._currentCityId(),
            hasCar=params["hasCar"],
        )
        self.client.setTargetHotel(self._currentHotelId())

    def _fillCities(self):
        self.comboCity.blockSignals(True)
        self.comboCity.clear()
        for c in self.cities:
            label = c["name"] + (
                f" — {c['region']}" if c.get("region") and c["region"] != c["name"] else ""
            )
            self.comboCity.addItem(label, c["id"])
        self.comboCity.blockSignals(False)
        if self.cities:
            self.comboCity.setCurrentIndex(0)
            self._updateCityDesc()

    def _updateCityDesc(self):
        idx = self.comboCity.currentIndex()
        self.lblCityDesc.setText(
            self.cities[idx].get("description", "") if 0 <= idx < len(self.cities) else ""
        )

    def _fillHotels(self):
        self.comboHotel.blockSignals(True)
        self.comboHotel.clear()
        cityId = self._currentCityId()
        hotels = sorted(
            (
                d
                for d in (self.client.getCatalog(cityId) if cityId >= 0 else [])
                if self._isHotel(d)
            ),
            key=lambda d: str(d.get("name", "")),
        )
        for hotel in hotels:
            self.comboHotel.addItem(hotel["name"], hotel["id"])
        self.comboHotel.blockSignals(False)
        self.lblHotelHint.setText(
            f"Hotels in this city: {len(hotels)}. Each day starts and ends at the selected hotel."
            if hotels
            else "No hotels found in this city. Add a destination tagged hotel/accommodation."
        )

    def _fillCatalogTable(self, rows):
        self.tableCatalog.setSortingEnabled(False)
        self.tableCatalog.setRowCount(0)
        for d in rows:
            r = self.tableCatalog.rowCount()
            self.tableCatalog.insertRow(r)
            vals = [
                d["type"],
                d["name"],
                d["cost"],
                d["rating"],
                d["openHour"],
                d["closeHour"],
                ", ".join(d.get("tags", [])),
                d.get("details", ""),
            ]
            for col, v in enumerate(vals):
                self.tableCatalog.setItem(r, col, item(v, numeric=col in CatalogNumeric))
        self.tableCatalog.setSortingEnabled(True)
        self._applySearchFilter()
        self.lblCatalogInfo.setText(f"Showing destinations: {self.tableCatalog.rowCount()}")

    def _applySearchFilter(self):
        text = self._searchText.lower()
        for r in range(self.tableCatalog.rowCount()):
            if not text:
                self.tableCatalog.setRowHidden(r, False)
            else:
                hay = " ".join(
                    self.tableCatalog.item(r, c).text() for c in CatalogSearchColumns
                ).lower()
                self.tableCatalog.setRowHidden(r, text not in hay)

    def _showError(self, title, message):
        QMessageBox.warning(self, title, message)
        self.statusBar().showMessage(message)

    # ---------- обробники ----------
    def _autoLoadDb(self):
        if not self._requireClient():
            return
        try:
            self.client.loadData(self.dbPath)
        except RuntimeError as e:
            self.lblDbInfo.setText(f"Database: failed to load ({e})")
            self._showError("Database load error", str(e))
            return
        self.cities = self.client.getCities()
        self._fillCities()
        self._buildTabs()
        self.lblDbInfo.setText(
            f"Database (auto-loaded): {os.path.basename(self.dbPath)} — "
            f"{len(self.cities)} cities, {self.client.catalogSize()} destinations, {self.client.routesCount()} graph edges"
        )
        self.statusBar().showMessage(
            f"Database loaded automatically: {self.dbPath} — fill in the tourist profile"
        )
        self._autoLoadSavedPlan()
        self.stack.setCurrentIndex(0)

    def onBackToProfile(self):
        self.stack.setCurrentIndex(0)
        self.statusBar().showMessage("Changed to profile editing")

    def onCityChanged(self, _index):
        self._updateCityDesc()
        if not self._requireClient():
            return
        cityId = self._currentCityId()
        self._fillHotels()
        if cityId >= 0:
            try:
                self._applyProfile()
            except Exception:
                pass
        self.statusBar().showMessage(f"Selected city: {self.comboCity.currentText()}")
        self.onShowCatalog()

    def onHotelChanged(self, _index):
        hotelId = self._currentHotelId()
        if hotelId >= 0 and self.client:
            try:
                self._applyProfile()
            except Exception as e:
                self._showError("Hotel selection error", str(e))
                return
            self.statusBar().showMessage(
                f"Hotel: {self.client.destinationName(hotelId)} — daily start and finish"
            )

    def onShowCatalog(self):
        if not self._requireClient():
            return
        self._fillCatalogTable(self.client.getCatalog(self._currentCityId()))
        self.tabs.setCurrentIndex(0)

    def onFilter(self):
        if not self._requireClient():
            return
        self._applyProfile()
        rows = self.client.filterDestinations()
        self._fillCatalogTable(rows)
        self.statusBar().showMessage(f"Filter (linear search) found destinations: {len(rows)}")
        self.tabs.setCurrentIndex(0)

    def onSorted(self):
        if not self._requireClient():
            return
        self._applyProfile()
        rows = self.client.sortedDestinations()
        self._fillCatalogTable(rows)
        self.comboSort.blockSignals(True)
        self.comboSort.setCurrentIndex(1)
        self.comboSort.blockSignals(False)
        self.statusBar().showMessage(f"Sorted by relevance: {len(rows)} destinations")
        self.tabs.setCurrentIndex(0)

    def onSearchChanged(self, text):
        self._searchText = text
        self._applySearchFilter()

    def onSortChanged(self, index):
        if index == 1:
            self.onSorted()
        elif index in SortColumnMap:
            order = (
                Qt.SortOrder.AscendingOrder
                if SortAscending[index]
                else Qt.SortOrder.DescendingOrder
            )
            self.tableCatalog.sortItems(SortColumnMap[index], order)

    def onGenerate(self):
        if not self._requireClient():
            return
        if self._currentHotelId() < 0:
            self._showError(
                "Hotel not selected",
                "Select a hotel in the selected city so each day can start and end there.",
            )
            return
        try:
            self._applyProfile()
            plan = self.client.generatePlan()
        except Exception as e:
            self._showError("Plan generation error", str(e))
            return
        self.lastPlan = plan
        self._fillPlanTree(plan)
        self._fillMetrics(plan)
        self.statusBar().showMessage(
            f"Plan generated: cost {plan.get('totalCost', 0):g} EUR, remaining {plan.get('remainingBudget', 0):g} EUR"
        )
        self.tabs.setCurrentIndex(1)

    def onSavePlan(self):
        if self.lastPlan is None:
            self._showError("No plan to save", "Generate a plan first, then save it")
            return
        try:
            os.makedirs(PlansDir, exist_ok=True)
            tourist = str(self.lastPlan.get("tourist", "tourist")).strip() or "tourist"
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in tourist)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(PlansDir, f"{safe}_{ts}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.lastPlan, f, ensure_ascii=False, indent=2)
            self.statusBar().showMessage(f"Plan saved: {os.path.basename(path)}")
        except OSError as e:
            self._showError("Save error", str(e))

    def onLoadPlan(self):
        if not os.path.isdir(PlansDir):
            self._showError("No saved plans", f"Folder not found: {PlansDir}")
            return
        files = sorted(
            f for f in os.listdir(PlansDir) if f.endswith(".json")
        )
        if not files:
            self._showError("No saved plans", "No plan files in the Plans folder")
            return
        # Build list of (display name = tourist profile name, filename)
        entries = []
        for fn in files:
            try:
                with open(os.path.join(PlansDir, fn), "r", encoding="utf-8") as f:
                    plan = json.load(f)
                name = str(plan.get("tourist", "")).strip() or fn
            except (OSError, json.JSONDecodeError):
                name = fn
            entries.append((name, fn))

        dlg = QDialog(self)
        dlg.setWindowTitle("Load saved plan")
        dlgLay = QVBoxLayout(dlg)
        dlgLay.addWidget(QLabel("Select a saved plan (profile name):"))
        lst = QListWidget()
        for name, fn in entries:
            lst.addItem(f"{name}  ({fn})")
        dlgLay.addWidget(lst)
        btnBox = QHBoxLayout()
        btnOk = QPushButton("Load")
        btnCancel = QPushButton("Cancel")
        btnBox.addWidget(btnOk)
        btnBox.addWidget(btnCancel)
        dlgLay.addLayout(btnBox)
        btnOk.clicked.connect(dlg.accept)
        btnCancel.clicked.connect(dlg.reject)
        if dlg.exec() != QDialog.DialogCode.Accepted or lst.currentRow() < 0:
            return
        fn = entries[lst.currentRow()][1]
        try:
            with open(os.path.join(PlansDir, fn), "r", encoding="utf-8") as f:
                plan = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            self._showError("Load error", str(e))
            return
        if self.client:
            plan = self.client.enrichPlan(plan)
        self.lastPlan = plan
        self._fillPlanTree(plan)
        self._fillMetrics(plan)
        self.statusBar().showMessage(
            f"Plan loaded: {entries[lst.currentRow()][0]} — cost {plan.get('totalCost', 0):g} EUR"
        )
        self.stack.setCurrentIndex(1)
        self.tabs.setCurrentIndex(1)

    def _autoLoadSavedPlan(self):
        if not os.path.isdir(PlansDir):
            return
        files = sorted(f for f in os.listdir(PlansDir) if f.endswith(".json"))
        if not files:
            return
        try:
            with open(os.path.join(PlansDir, files[-1]), "r", encoding="utf-8") as f:
                plan = json.load(f)
            if self.client:
                plan = self.client.enrichPlan(plan)
            self.lastPlan = plan
            self._fillPlanTree(plan)
            self._fillMetrics(plan)
            self.statusBar().showMessage(
                f"Saved plan auto-loaded: {plan.get('tourist', '')} — cost {plan.get('totalCost', 0):g} EUR"
            )
        except (OSError, json.JSONDecodeError):
            pass

    def _fillPlanTree(self, plan):
        self.treePlan.clear()
        for day in plan.get("days", []):
            tTime = tCost = 0.0
            node = QTreeWidgetItem(self.treePlan, [f"Day {day['day']}", "", "", ""])
            node.setFirstColumnSpanned(True)
            f = node.font(0)
            f.setBold(True)
            node.setFont(0, f)
            for it in day.get("items", []):
                dest = it.get("destination") or {}
                transfers = it.get("transfers", [])
                for t in transfers:
                    action = "transfer" if dest else "return"
                    QTreeWidgetItem(
                        node,
                        [
                            f"→ {action} {t.get('fromName') or 'Unknown destination'} → "
                            f"{t.get('toName') or 'Unknown destination'}",
                            f"{t['timeHours']:.3f}",
                            f"{t['cost']:g}",
                            f"{t['distanceKm']:g} km — {fmt_transport(t.get('lane', {}))}",
                        ],
                    )
                    tTime += t["timeHours"]
                    tCost += t["cost"]
                if dest:
                    QTreeWidgetItem(
                        node,
                        [
                            f"• {dest['name']}",
                            f"{dest.get('visitDuration', 0):g}",
                            f"{dest.get('cost', 0):g}",
                            f"{dest.get('type', '')}, rating {dest.get('rating', 0):g}, "
                            f"hours {dest.get('openHour', 0):g}–{dest.get('closeHour', 0):g}, tags: {', '.join(dest.get('tags', []))}",
                        ],
                    )
                    tTime += dest.get("visitDuration", 0)
                    tCost += dest.get("cost", 0)
            node.setText(1, f"{tTime:.2f}")
            node.setText(2, f"{tCost:g}")
        self.treePlan.expandAll()

    def _fillMetrics(self, plan):
        cityId = plan.get("targetCityId", -1)
        hotelId = plan.get("targetHotelId", -1)
        cityName = plan.get("targetCityName") or (
            self.client.cityName(cityId) if self.client and cityId >= 0 else "Not selected"
        )
        hotelName = plan.get("targetHotelName") or (
            self.client.destinationName(hotelId)
            if self.client and hotelId >= 0
            else "Not selected"
        )
        self.lblMetrics.setText(
            f"Total cost: {plan.get('totalCost', 0):g} EUR\nRemaining budget: {plan.get('remainingBudget', 0):g} EUR\n"
            f"Travel time: {plan.get('totalTravelTime', 0):.2f} h\nTime on site: {plan.get('totalVisitTime', 0):.2f} h\n"
            f"Total plan time: {plan.get('totalDuration', 0):.2f} h\nSelected city: {cityName}\n"
            f"Hotel: {hotelName}"
        )
        self.txtSummary.setPlainText(plan.get("summary", ""))
