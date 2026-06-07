from datetime import datetime
from typing import Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class PDFBuilder:
    """Builds report PDFs from activity record dictionaries."""

    @staticmethod
    def _should_use_landscape(records: List[Dict], columns: List[str], headers: Dict[str, str]) -> bool:
        """Choose orientation by estimating content density across columns and sample values."""
        if len(columns) >= 11:
            return True

        header_lengths = [len(headers.get(col, col.replace("_", " ").title())) for col in columns]
        max_header_len = max(header_lengths) if header_lengths else 0

        sample_rows = records[: min(10, len(records))]
        max_cell_len = 0
        for row in sample_rows:
            for col in columns:
                cell_text = str(row.get(col, ""))
                max_cell_len = max(max_cell_len, len(cell_text))

        # Wide labels or values need landscape even for smaller column counts.
        if max_header_len > 18 or max_cell_len > 24:
            return True

        # Compact data can stay portrait.
        return False

    @staticmethod
    def _calculate_column_widths(
        records: List[Dict],
        columns: List[str],
        headers: Dict[str, str],
        available_width: float,
    ) -> List[float]:
        """Fit table into page width by distributing space from content weights."""
        sample_rows = records[: min(20, len(records))]
        weights: List[float] = []

        for col in columns:
            header_text = headers.get(col, col.replace("_", " ").title())
            max_len = len(header_text)
            for row in sample_rows:
                value_len = len(str(row.get(col, "")))
                if value_len > max_len:
                    max_len = value_len

            # Keep long text from dominating and guarantee minimum readable width.
            capped = min(max_len, 22)
            weights.append(float(max(6, capped)))

        total_weight = sum(weights) if weights else 1.0
        raw_widths = [(w / total_weight) * available_width for w in weights]

        min_width = 48.0
        widths = [max(min_width, width) for width in raw_widths]
        width_sum = sum(widths)
        if width_sum > available_width and width_sum > 0:
            scale = available_width / width_sum
            widths = [width * scale for width in widths]

        return widths

    @staticmethod
    def build_activity_report(
        records: List[Dict],
        output_path: str,
        title: str,
        columns: Optional[List[str]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> str:
        if columns is None:
            columns = [
                "sr_no",
                "module_type",
                "farmer_name",
                "village",
                "district",
                "tehsil",
                "contact_number",
                "activity_date",
                "department",
                "season",
                "activity_type",
            ]
        headers = headers or {}

        page_size = landscape(A4) if PDFBuilder._should_use_landscape(records, columns, headers) else A4
        doc = SimpleDocTemplate(
            output_path,
            pagesize=page_size,
            leftMargin=20,
            rightMargin=20,
            topMargin=24,
            bottomMargin=24,
        )
        styles = getSampleStyleSheet()
        header_cell_style = ParagraphStyle(
            "HeaderCell",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=9,
            textColor=colors.white,
            alignment=0,
            wordWrap="CJK",
        )
        body_cell_style = ParagraphStyle(
            "BodyCell",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=7,
            leading=8,
            textColor=colors.black,
            alignment=0,
            wordWrap="CJK",
        )
        story = [
            Paragraph(title, styles["Title"]),
            Spacer(1, 12),
            Paragraph(f"Generated On: {datetime.now():%Y-%m-%d %H:%M:%S}", styles["Normal"]),
            Spacer(1, 12),
        ]

        table_data = [[Paragraph(headers.get(col, col.replace("_", " ").title()), header_cell_style) for col in columns]]

        for row in records:
            table_data.append([Paragraph(str(row.get(col, "")), body_cell_style) for col in columns])

        col_widths = PDFBuilder._calculate_column_widths(records, columns, headers, doc.width)
        table = Table(table_data, repeatRows=1, colWidths=col_widths)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E8B57")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
                ]
            )
        )
        story.append(table)
        doc.build(story)
        return output_path
