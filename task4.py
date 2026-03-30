from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import unittest
from unittest.mock import MagicMock, patch




@dataclass(frozen=True)   # frozen=True → immutability + __hash__ + __eq__ по значению
class BankDetails:

    account: str
    bank_name: str
    routing_number: str

    def display(self) -> str:
        return f"{self.bank_name} {self.account} ({self.routing_number})"

    def __post_init__(self):
        if not self.account:
            raise ValueError("Bank account cannot be empty")
        if not self.routing_number:
            raise ValueError("Routing number cannot be empty")


@dataclass(frozen=True)
class Address:
    street: str
    city: str
    zip_code: str
    country: str

    def full(self) -> str:
        return f"{self.street}, {self.city}, {self.zip_code}, {self.country}"




@dataclass
class SalaryCalculation:
    base_salary: float
    hours_worked: int
    overtime_hours: int
    tax_rate: float
    pension_rate: float
    health_insurance_rate: float

    def gross(self) -> float:
        return self.base_salary + (self.overtime_hours * self.base_salary / 160 * 1.5)

    def net(self) -> float:
        g = self.gross()
        return g - g * self.tax_rate - g * self.pension_rate - g * self.health_insurance_rate




class Employee:


    def __init__(
        self,
        name: str,
        department: str,
        salary_calculation: SalaryCalculation,
        bank_details: BankDetails,
        address: Address,
    ):
        self._name = name
        self._department = department
        self._salary = salary_calculation
        self._bank = bank_details
        self._address = address

    @property
    def name(self) -> str:
        return self._name

    def send_payslip(
        self,
        postal_service,
        bank_service,
        logger,
    ) -> None:
        net = self._salary.net()
        postal_service.send(self._address.full(), f"Payslip: {net:.2f}")
        bank_service.transfer(self._bank.display(), net)
        logger.log(f"{self._name} paid {net:.2f} to {self._bank.display()}")



class TestBankDetails(unittest.TestCase):
    def test_value_equality(self):
        b1 = BankDetails("ACC123", "BankA", "000111")
        b2 = BankDetails("ACC123", "BankA", "000111")
        self.assertEqual(b1, b2)

    def test_value_inequality(self):
        b1 = BankDetails("ACC123", "BankA", "000111")
        b2 = BankDetails("ACC999", "BankA", "000111")
        self.assertNotEqual(b1, b2)

    def test_immutability(self):
        b = BankDetails("ACC123", "BankA", "000111")
        with self.assertRaises(Exception):
            b.account = "CHANGED"  # type: ignore

    def test_display(self):
        b = BankDetails("ACC123", "BankA", "000111")
        self.assertEqual(b.display(), "BankA ACC123 (000111)")

    def test_empty_account_raises(self):
        with self.assertRaises(ValueError):
            BankDetails("", "BankA", "000111")

    def test_hashable(self):
        b = BankDetails("ACC123", "BankA", "000111")
        s = {b}
        self.assertIn(b, s)


class TestAddress(unittest.TestCase):
    def test_value_equality(self):
        a1 = Address("Main St 1", "NY", "10001", "US")
        a2 = Address("Main St 1", "NY", "10001", "US")
        self.assertEqual(a1, a2)

    def test_immutability(self):
        a = Address("Main St 1", "NY", "10001", "US")
        with self.assertRaises(Exception):
            a.city = "LA"  # type: ignore

    def test_full_address(self):
        a = Address("Main St 1", "NY", "10001", "US")
        self.assertEqual(a.full(), "Main St 1, NY, 10001, US")


class TestSalaryCalculation(unittest.TestCase):
    def setUp(self):
        self.salary = SalaryCalculation(
            base_salary=1000.0,
            hours_worked=160,
            overtime_hours=10,
            tax_rate=0.2,
            pension_rate=0.05,
            health_insurance_rate=0.03,
        )

    def test_gross_includes_overtime(self):
        # base=1000, overtime=10 * 1000/160 * 1.5 = 93.75
        expected_gross = 1000 + 10 * (1000 / 160) * 1.5
        self.assertAlmostEqual(self.salary.gross(), expected_gross, places=2)

    def test_net_deducts_all(self):
        g = self.salary.gross()
        expected_net = g * (1 - 0.2 - 0.05 - 0.03)
        self.assertAlmostEqual(self.salary.net(), expected_net, places=2)


class TestEmployee(unittest.TestCase):
    def setUp(self):
        self.employee = Employee(
            name="Alice",
            department="Engineering",
            salary_calculation=SalaryCalculation(1000, 160, 0, 0.2, 0.05, 0.03),
            bank_details=BankDetails("ACC001", "BigBank", "123456"),
            address=Address("Baker St 221B", "London", "NW1 6XE", "UK"),
        )

    def test_send_payslip_calls_services(self):
        postal = MagicMock()
        bank = MagicMock()
        logger = MagicMock()

        self.employee.send_payslip(postal, bank, logger)

        postal.send.assert_called_once()
        bank.transfer.assert_called_once()
        logger.log.assert_called_once()

    def test_send_payslip_passes_correct_address(self):
        postal = MagicMock()
        bank = MagicMock()
        logger = MagicMock()

        self.employee.send_payslip(postal, bank, logger)
        args = postal.send.call_args[0]
        self.assertIn("London", args[0])

    def test_demeter_law_no_chain_access(self):

        import inspect
        src = inspect.getsource(Employee.send_payslip)
        self.assertNotIn("._bank.account", src)
        self.assertNotIn("._bank.bank_name", src)
        self.assertNotIn("._address.street", src)
        self.assertNotIn("._address.city", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
