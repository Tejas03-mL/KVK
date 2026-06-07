from datetime import datetime, timedelta
from math import ceil

from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.activity_service import ActivityService
from services.report_service import ReportService


class ReportsWidget(QWidget):
    """Report table with filters, pagination, and PDF/CSV export."""

    def __init__(self, current_user):
        super().__init__()
        self.current_user = current_user
        self.departments = ActivityService.list_departments()
        self.current_records = []
        self.current_filters = {
            "date_mode": "All Dates",
            "start_date": None,
            "end_date": None,
            "department_id": None,
            "module_type": "All",
            "mobile_number": "",
        }
        self.current_page = 1
        self.page_size = 200
        self.total_records = 0
        self._build_ui()
        self._apply_filters()

    def _date_mode_suffix(self, mode: str, start_date=None, end_date=None) -> str:
        normalized_mode = mode.strip().lower().replace(" ", "_")
        if mode == "Custom Range" and start_date and end_date:
            return f"custom_range_{start_date:%Y%m%d}_to_{end_date:%Y%m%d}"
        return normalized_mode or "all_dates"

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        self.title_label = QLabel("Reports")
        self.title_label.setObjectName("CardTitle")
        root.addWidget(self.title_label)

        filter_card = QFrame()
        filter_card.setObjectName("Card")
        filter_layout = QHBoxLayout(filter_card)

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDate(QDate.currentDate().addMonths(-1))

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDate(QDate.currentDate())

        self.date_mode_combo = QComboBox()
        self.date_mode_combo.addItems(["All Dates", "Today", "Last 7 Days", "Last 30 Days", "Custom Range"])
        self.date_mode_combo.currentTextChanged.connect(self._on_date_mode_changed)

        self.department_combo = QComboBox()
        self.department_combo.addItem("All", None)
        for dept in self.departments:
            self.department_combo.addItem(dept.name, dept.id)

        self.module_combo = QComboBox()
        self.module_combo.addItems(["All"] + ActivityService.MODULES)

        self.mobile_input = QLineEdit()
        self.mobile_input.setPlaceholderText("Mobile No.")

        apply_btn = QPushButton("Apply Filters")
        apply_btn.clicked.connect(self._apply_filters)

        export_pdf_btn = QPushButton("Export PDF")
        export_csv_btn = QPushButton("Export CSV")
        export_pdf_btn.clicked.connect(self._export_pdf)
        export_csv_btn.clicked.connect(self._export_csv)

        filter_layout.addWidget(QLabel("Date Mode"))
        filter_layout.addWidget(self.date_mode_combo)
        filter_layout.addWidget(QLabel("From"))
        filter_layout.addWidget(self.start_date)
        filter_layout.addWidget(QLabel("To"))
        filter_layout.addWidget(self.end_date)
        filter_layout.addWidget(QLabel("Department"))
        filter_layout.addWidget(self.department_combo)
        filter_layout.addWidget(QLabel("Module"))
        filter_layout.addWidget(self.module_combo)
        filter_layout.addWidget(QLabel("Mobile No."))
        filter_layout.addWidget(self.mobile_input)
        filter_layout.addWidget(apply_btn)
        filter_layout.addWidget(export_pdf_btn)
        filter_layout.addWidget(export_csv_btn)

        root.addWidget(filter_card)

        self._on_date_mode_changed(self.date_mode_combo.currentText())

        table_card = QFrame()
        table_card.setObjectName("Card")
        table_layout = QVBoxLayout(table_card)

        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        table_layout.addWidget(self.table)

        pager = QHBoxLayout()
        self.prev_btn = QPushButton("Previous")
        self.next_btn = QPushButton("Next")
        self.page_label = QLabel("Page 1")
        self.prev_btn.clicked.connect(self._prev_page)
        self.next_btn.clicked.connect(self._next_page)
        pager.addWidget(self.prev_btn)
        pager.addWidget(self.next_btn)
        pager.addWidget(self.page_label)
        pager.addStretch(1)
        table_layout.addLayout(pager)

        root.addWidget(table_card)

    def _active_filters(self) -> dict:
        mode = self.date_mode_combo.currentText()
        start_date = None
        end_date = None

        if mode == "Today":
            today = QDate.currentDate().toPyDate()
            start_date = today
            end_date = today
        elif mode == "Last 7 Days":
            end_date = QDate.currentDate().toPyDate()
            start_date = end_date - timedelta(days=7)
        elif mode == "Last 30 Days":
            end_date = QDate.currentDate().toPyDate()
            start_date = end_date - timedelta(days=30)
        elif mode == "Custom Range":
            start_date = self.start_date.date().toPyDate()
            end_date = self.end_date.date().toPyDate()

        return {
            "date_mode": mode,
            "start_date": start_date,
            "end_date": end_date,
            "department_id": self.department_combo.currentData(),
            "module_type": self.module_combo.currentText(),
            "mobile_number": self.mobile_input.text().strip(),
        }

    def _apply_filters(self, reset_page: bool = True) -> None:
        if reset_page:
            self.current_page = 1
        filters = self._active_filters()
        self.current_filters = filters
        self.current_records, self.total_records = ReportService.query_records(
            start_date=filters["start_date"],
            end_date=filters["end_date"],
            department_id=filters["department_id"],
            module_type=filters["module_type"],
            mobile_number=filters["mobile_number"],
            page=self.current_page,
            page_size=self.page_size,
        )
        self.title_label.setText("Reports")
        self._refresh_table()

    def _on_date_mode_changed(self, mode: str) -> None:
        show_custom = mode == "Custom Range"
        self.start_date.setVisible(show_custom)
        self.end_date.setVisible(show_custom)

    def _refresh_table(self) -> None:
        columns = ReportService.get_visible_columns(self.current_records, self.current_filters)
        labels = ReportService.get_header_labels(self.current_filters)

        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels([labels.get(col, col.replace("_", " ").title()) for col in columns])
        self.table.setRowCount(0)
        for row_idx, row in enumerate(self.current_records):
            self.table.insertRow(row_idx)
            for col_idx, col_name in enumerate(columns):
                value = row.get(col_name, "")
                self.table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))

        total_pages = max(1, ceil(self.total_records / self.page_size))
        self.page_label.setText(f"Page {self.current_page} of {total_pages} | Total records: {self.total_records}")

    def _export_pdf(self) -> None:
        if not self.current_records:
            QMessageBox.warning(self, "No Data", "Apply filters with available data before export.")
            return

        filters = self._active_filters()
        suffix = self._date_mode_suffix(filters["date_mode"], filters["start_date"], filters["end_date"])
        default_name = f"kvk_report_{suffix}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
        path, _ = QFileDialog.getSaveFileName(self, "Save PDF", default_name, "PDF Files (*.pdf)")
        if not path:
            return

        try:
            output = ReportService.export_pdf(self.current_records, path, "KVK Activity Report", filters)
            ReportService.record_report_generation(self.current_user.id, "KVK Activity Report", filters, output)
            QMessageBox.information(self, "Exported", f"PDF saved to: {output}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"PDF export failed: {exc}")

    def _export_csv(self) -> None:
        if not self.current_records:
            QMessageBox.warning(self, "No Data", "Apply filters with available data before export.")
            return

        filters = self._active_filters()
        suffix = self._date_mode_suffix(filters["date_mode"], filters["start_date"], filters["end_date"])
        default_name = f"kvk_report_{suffix}_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", default_name, "CSV Files (*.csv)")
        if not path:
            return

        try:
            output = ReportService.export_csv(self.current_records, path, filters)
            ReportService.record_report_generation(self.current_user.id, "KVK CSV Report", filters, output)
            QMessageBox.information(self, "Exported", f"CSV saved to: {output}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"CSV export failed: {exc}")

    def _prev_page(self) -> None:
        if self.current_page > 1:
            self.current_page -= 1
            self._apply_filters(reset_page=False)

    def _next_page(self) -> None:
        total_pages = max(1, ceil(self.total_records / self.page_size))
        if self.current_page < total_pages:
            self.current_page += 1
            self._apply_filters(reset_page=False)
