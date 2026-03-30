from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional
import unittest
from unittest.mock import MagicMock, patch




@dataclass
class Sale:
    id: int
    amount: float


@dataclass
class Item:
    name: str
    stock: int


@dataclass
class User:
    username: str
    active: bool




class ReportFormatter(ABC):
    @abstractmethod
    def header(self, title: str, from_date: date, to_date: date) -> str: ...

    @abstractmethod
    def row(self, label: str, value: str) -> str: ...

    @abstractmethod
    def footer(self, summary: str) -> str: ...

    @abstractmethod
    def no_data(self) -> str: ...


class TextFormatter(ReportFormatter):
    def header(self, title: str, from_date: date, to_date: date) -> str:
        return f"=== {title} ===\nPeriod: {from_date} - {to_date}\n"

    def row(self, label: str, value: str) -> str:
        return f"{label}: {value}\n"

    def footer(self, summary: str) -> str:
        return f"{summary}\n"

    def no_data(self) -> str:
        return "No data\n"


class CsvFormatter(ReportFormatter):
    def header(self, title: str, from_date: date, to_date: date) -> str:
        return f"title,period_from,period_to\n{title},{from_date},{to_date}\nlabel,value\n"

    def row(self, label: str, value: str) -> str:
        return f"{label},{value}\n"

    def footer(self, summary: str) -> str:
        return f"summary,{summary}\n"

    def no_data(self) -> str:
        return "no_data,true\n"


class HtmlFormatter(ReportFormatter):
    def header(self, title: str, from_date: date, to_date: date) -> str:
        return (
            f"<html><body><h1>{title}</h1>"
            f"<p>Period: {from_date} – {to_date}</p><table>"
        )

    def row(self, label: str, value: str) -> str:
        return f"<tr><td>{label}</td><td>{value}</td></tr>"

    def footer(self, summary: str) -> str:
        return f"</table><p>{summary}</p></body></html>"

    def no_data(self) -> str:
        return "</table><p>No data</p></body></html>"




class AbstractReportGenerator(ABC):


    def __init__(self, db, formatter: ReportFormatter):
        self._db = db
        self._formatter = formatter

    def generate(self, from_date: date, to_date: date) -> str:
        parts = [self._formatter.header(self.report_title(), from_date, to_date)]
        data = self._fetch_data(from_date, to_date)
        if not data:
            parts.append(self._formatter.no_data())
        else:
            for item in data:
                label, value = self._format_row(item)
                parts.append(self._formatter.row(label, value))
            parts.append(self._formatter.footer(self._summary(data)))
        return "".join(parts)

    @abstractmethod
    def report_title(self) -> str: ...

    @abstractmethod
    def _fetch_data(self, from_date: date, to_date: date) -> List: ...

    @abstractmethod
    def _format_row(self, item) -> tuple[str, str]: ...

    @abstractmethod
    def _summary(self, data: List) -> str: ...




class SalesReportGenerator(AbstractReportGenerator):
    def report_title(self) -> str:
        return "SALES REPORT"

    def _fetch_data(self, from_date: date, to_date: date) -> List[Sale]:
        return self._db.query(
            "SELECT * FROM sales WHERE date BETWEEN ? AND ?", from_date, to_date
        )

    def _format_row(self, item: Sale) -> tuple[str, str]:
        return str(item.id), f"{item.amount:.2f}"

    def _summary(self, data: List[Sale]) -> str:
        return f"Total: {sum(s.amount for s in data):.2f}"


class InventoryReportGenerator(AbstractReportGenerator):
    def report_title(self) -> str:
        return "INVENTORY REPORT"

    def _fetch_data(self, from_date: date, to_date: date) -> List[Item]:
        return self._db.query(
            "SELECT * FROM inventory WHERE updated BETWEEN ? AND ?", from_date, to_date
        )

    def _format_row(self, item: Item) -> tuple[str, str]:
        return item.name, f"{item.stock} units"

    def _summary(self, data: List[Item]) -> str:
        return f"Generated at: {datetime.now()}"


class UserActivityReportGenerator(AbstractReportGenerator):

    def report_title(self) -> str:
        return "USER ACTIVITY REPORT"

    def _fetch_data(self, from_date: date, to_date: date) -> List[User]:
        return self._db.query(
            "SELECT * FROM users WHERE last_login BETWEEN ? AND ?", from_date, to_date
        )

    def _format_row(self, item: User) -> tuple[str, str]:
        return item.username, "active" if item.active else "inactive"

    def _summary(self, data: List[User]) -> str:
        active = sum(1 for u in data if u.active)
        return f"Active users: {active}/{len(data)}"




class ReportHandler(ABC):
    def __init__(self):
        self._next: Optional[ReportHandler] = None

    def set_next(self, handler: ReportHandler) -> ReportHandler:
        self._next = handler
        return handler

    def handle(self, report: str, context: dict) -> str:
        result = self._process(report, context)
        if self._next:
            return self._next.handle(result, context)
        return result

    @abstractmethod
    def _process(self, report: str, context: dict) -> str: ...


class LoggingHandler(ReportHandler):
    def _process(self, report: str, context: dict) -> str:
        print(f"[LOG] Report '{context.get('title')}' generated, size={len(report)}")
        return report


class EmailHandler(ReportHandler):
    def __init__(self, email_service, recipient: str):
        super().__init__()
        self._email_service = email_service
        self._recipient = recipient

    def _process(self, report: str, context: dict) -> str:
        subject = f"Report: {context.get('title', 'Report')}"
        self._email_service.send(self._recipient, subject, report)
        return report


class ArchiveHandler(ReportHandler):
    def __init__(self, archive_service):
        super().__init__()
        self._archive = archive_service

    def _process(self, report: str, context: dict) -> str:
        filename = f"{context.get('title', 'report')}_{datetime.now().date()}.txt"
        self._archive.save(filename, report)
        return report




class TestSalesReportGenerator(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.gen = SalesReportGenerator(self.db, TextFormatter())

    def test_generates_with_data(self):
        self.db.query.return_value = [Sale(1, 100.0), Sale(2, 200.0)]
        result = self.gen.generate(date(2024, 1, 1), date(2024, 1, 31))
        self.assertIn("SALES REPORT", result)
        self.assertIn("Total: 300.00", result)

    def test_generates_no_data(self):
        self.db.query.return_value = []
        result = self.gen.generate(date(2024, 1, 1), date(2024, 1, 31))
        self.assertIn("No data", result)


class TestInventoryReportGenerator(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.gen = InventoryReportGenerator(self.db, CsvFormatter())

    def test_csv_format(self):
        self.db.query.return_value = [Item("Widget", 42)]
        result = self.gen.generate(date(2024, 1, 1), date(2024, 1, 31))
        self.assertIn("Widget,42 units", result)


class TestChainOfResponsibility(unittest.TestCase):
    def test_chain_processes_in_order(self):
        email_service = MagicMock()
        archive_service = MagicMock()

        log_handler = LoggingHandler()
        email_handler = EmailHandler(email_service, "manager@co.com")
        archive_handler = ArchiveHandler(archive_service)

        log_handler.set_next(email_handler).set_next(archive_handler)

        report = "Sample report content"
        context = {"title": "SALES REPORT"}
        result = log_handler.handle(report, context)

        self.assertEqual(result, report)
        email_service.send.assert_called_once()
        archive_service.save.assert_called_once()


class TestHtmlFormatter(unittest.TestCase):
    def test_produces_html(self):
        fmt = HtmlFormatter()
        h = fmt.header("TEST", date(2024, 1, 1), date(2024, 1, 31))
        self.assertIn("<html>", h)
        self.assertIn("<h1>TEST</h1>", h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
