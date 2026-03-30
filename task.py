from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional
import smtplib
from unittest.mock import MagicMock




@dataclass
class OrderItem:
    item_id: str
    quantity: int
    price: float


@dataclass
class Order:
    id: int
    user_id: str
    items: Dict[str, int]
    total: float
    status: str = "new"



class DiscountStrategy(ABC):
    @abstractmethod
    def apply(self, total: float) -> float: ...


class NoDiscount(DiscountStrategy):
    def apply(self, total: float) -> float:
        return total


class PercentageDiscount(DiscountStrategy):
    def __init__(self, percent: float):
        self._factor = 1 - percent / 100

    def apply(self, total: float) -> float:
        return total * self._factor


class DiscountRegistry:
    _codes: Dict[str, DiscountStrategy] = {
        "SAVE10": PercentageDiscount(10),
        "SAVE20": PercentageDiscount(20),
    }

    @classmethod
    def get(cls, promo_code: Optional[str]) -> DiscountStrategy:
        if promo_code is None:
            return NoDiscount()
        return cls._codes.get(promo_code, NoDiscount())

    @classmethod
    def register(cls, code: str, strategy: DiscountStrategy) -> None:
        cls._codes[code] = strategy



class UserValidator:

    def validate(self, user_id: str, users: dict) -> None:
        if user_id not in users:
            raise ValueError("User not found")
        if users[user_id].get("banned"):
            raise ValueError("User is banned")


class InventoryValidator:

    def validate(self, items: Dict[str, int], inventory: dict) -> None:
        for item_id, qty in items.items():
            if item_id not in inventory:
                raise ValueError(f"Item {item_id} not found")
            if inventory[item_id]["stock"] < qty:
                raise ValueError(f"Insufficient stock for {item_id}")



class PriceCalculator:


    def __init__(self, tax_rate: float):
        self._tax_rate = tax_rate

    def calculate(self, items: Dict[str, int], inventory: dict,
                  discount: DiscountStrategy) -> float:
        subtotal = sum(
            inventory[item_id]["price"] * qty
            for item_id, qty in items.items()
        )
        discounted = discount.apply(subtotal)
        return discounted * (1 + self._tax_rate)




class InventoryService:

    def reserve(self, items: Dict[str, int], inventory: dict) -> None:
        for item_id, qty in items.items():
            inventory[item_id]["stock"] -= qty




class OrderRepository:

    def __init__(self, db_conn):
        self._db = db_conn
        self._orders = []

    def save(self, order: Order) -> Order:
        order = Order(
            id=len(self._orders) + 1,
            user_id=order.user_id,
            items=order.items,
            total=order.total,
        )
        self._orders.append(order)
        self._db.execute(f"INSERT INTO orders VALUES ({order})")
        return order



class NotificationService(ABC):
    @abstractmethod
    def notify(self, user_email: str, order: Order) -> None: ...


class EmailNotificationService(NotificationService):

    def __init__(self, smtp_host: str, smtp_port: int):
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port

    def notify(self, user_email: str, order: Order) -> None:
        server = smtplib.SMTP(self._smtp_host, self._smtp_port)
        server.sendmail(
            "shop@store.com",
            user_email,
            f"Order {order.id} confirmed. Total: {order.total:.2f}",
        )
        server.quit()




class OrderManager:


    def __init__(
        self,
        user_validator: UserValidator,
        inventory_validator: InventoryValidator,
        price_calculator: PriceCalculator,
        inventory_service: InventoryService,
        order_repository: OrderRepository,
        notification_service: NotificationService,
        users: dict,
        inventory: dict,
    ):
        self._user_validator = user_validator
        self._inventory_validator = inventory_validator
        self._price_calculator = price_calculator
        self._inventory_service = inventory_service
        self._order_repository = order_repository
        self._notification_service = notification_service
        self._users = users
        self._inventory = inventory

    def create_order(
        self, user_id: str, items: Dict[str, int], promo_code: Optional[str] = None
    ) -> Order:
        self._user_validator.validate(user_id, self._users)
        self._inventory_validator.validate(items, self._inventory)

        discount = DiscountRegistry.get(promo_code)
        total = self._price_calculator.calculate(items, self._inventory, discount)

        self._inventory_service.reserve(items, self._inventory)

        order = self._order_repository.save(
            Order(id=0, user_id=user_id, items=items, total=total)
        )
        self._notification_service.notify(self._users[user_id]["email"], order)
        return order




import unittest
from unittest.mock import patch, MagicMock


class TestUserValidator(unittest.TestCase):
    def setUp(self):
        self.validator = UserValidator()
        self.users = {
            "u1": {"email": "a@b.com", "banned": False},
            "banned": {"email": "c@d.com", "banned": True},
        }

    def test_valid_user_passes(self):
        self.validator.validate("u1", self.users)  # No exception

    def test_unknown_user_raises(self):
        with self.assertRaises(ValueError, msg="User not found"):
            self.validator.validate("unknown", self.users)

    def test_banned_user_raises(self):
        with self.assertRaises(ValueError, msg="User is banned"):
            self.validator.validate("banned", self.users)


class TestInventoryValidator(unittest.TestCase):
    def setUp(self):
        self.validator = InventoryValidator()
        self.inventory = {
            "item1": {"price": 10.0, "stock": 5},
            "item2": {"price": 20.0, "stock": 0},
        }

    def test_valid_items_pass(self):
        self.validator.validate({"item1": 2}, self.inventory)

    def test_unknown_item_raises(self):
        with self.assertRaises(ValueError):
            self.validator.validate({"ghost": 1}, self.inventory)

    def test_insufficient_stock_raises(self):
        with self.assertRaises(ValueError):
            self.validator.validate({"item2": 1}, self.inventory)


class TestDiscountStrategy(unittest.TestCase):
    def test_no_discount(self):
        self.assertEqual(NoDiscount().apply(100), 100)

    def test_10_percent_discount(self):
        self.assertAlmostEqual(PercentageDiscount(10).apply(100), 90)

    def test_20_percent_discount(self):
        self.assertAlmostEqual(PercentageDiscount(20).apply(100), 80)

    def test_registry_returns_no_discount_for_unknown_code(self):
        strategy = DiscountRegistry.get("INVALID")
        self.assertIsInstance(strategy, NoDiscount)

    def test_registry_extension_without_modifying_existing_code(self):
        DiscountRegistry.register("HALF", PercentageDiscount(50))
        self.assertAlmostEqual(DiscountRegistry.get("HALF").apply(100), 50)


class TestPriceCalculator(unittest.TestCase):
    def setUp(self):
        self.calc = PriceCalculator(tax_rate=0.1)
        self.inventory = {"item1": {"price": 100.0, "stock": 10}}

    def test_price_with_no_discount_and_tax(self):
        result = self.calc.calculate({"item1": 2}, self.inventory, NoDiscount())
        self.assertAlmostEqual(result, 220.0)  # 200 * 1.1

    def test_price_with_10_percent_discount(self):
        result = self.calc.calculate(
            {"item1": 1}, self.inventory, PercentageDiscount(10)
        )
        self.assertAlmostEqual(result, 99.0)  # 100 * 0.9 * 1.1


class TestOrderManager(unittest.TestCase):
    def setUp(self):
        self.users = {"u1": {"email": "u@example.com", "banned": False}}
        self.inventory = {"p1": {"price": 50.0, "stock": 10}}

        mock_db = MagicMock()
        mock_notification = MagicMock(spec=NotificationService)

        self.manager = OrderManager(
            user_validator=UserValidator(),
            inventory_validator=InventoryValidator(),
            price_calculator=PriceCalculator(tax_rate=0.0),
            inventory_service=InventoryService(),
            order_repository=OrderRepository(mock_db),
            notification_service=mock_notification,
            users=self.users,
            inventory=self.inventory,
        )
        self.mock_notification = mock_notification

    def test_create_order_success(self):
        order = self.manager.create_order("u1", {"p1": 2})
        self.assertEqual(order.total, 100.0)
        self.assertEqual(self.inventory["p1"]["stock"], 8)
        self.mock_notification.notify.assert_called_once()

    def test_create_order_with_promo(self):
        order = self.manager.create_order("u1", {"p1": 2}, promo_code="SAVE10")
        self.assertAlmostEqual(order.total, 90.0)

    def test_invalid_user_raises(self):
        with self.assertRaises(ValueError):
            self.manager.create_order("unknown", {"p1": 1})


if __name__ == "__main__":
    unittest.main(verbosity=2)