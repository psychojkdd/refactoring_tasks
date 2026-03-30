from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional
import unittest



class VendingMachineState(ABC):

    @abstractmethod
    def insert_coin(self, machine: "VendingMachine", amount: float) -> None: ...

    @abstractmethod
    def select_product(self, machine: "VendingMachine", product_id: str) -> None: ...

    @abstractmethod
    def cancel(self, machine: "VendingMachine") -> None: ...

    @abstractmethod
    def refill(self, machine: "VendingMachine", product_id: str, qty: int) -> None: ...




class IdleState(VendingMachineState):

    def insert_coin(self, machine: "VendingMachine", amount: float) -> None:
        machine.balance += amount
        machine.output(f"Accepted {amount}. Balance: {machine.balance:.2f}")
        machine.set_state(machine.has_money_state)

    def select_product(self, machine: "VendingMachine", product_id: str) -> None:
        machine.output("Please insert money first")

    def cancel(self, machine: "VendingMachine") -> None:
        machine.output("Nothing to cancel")

    def refill(self, machine: "VendingMachine", product_id: str, qty: int) -> None:
        if product_id in machine.products:
            machine.products[product_id]["stock"] += qty
            machine.output(f"Refilled {product_id}: +{qty} units")


class HasMoneyState(VendingMachineState):

    def insert_coin(self, machine: "VendingMachine", amount: float) -> None:
        machine.balance += amount
        machine.output(f"Added {amount}. Balance: {machine.balance:.2f}")

    def select_product(self, machine: "VendingMachine", product_id: str) -> None:
        product = machine.products.get(product_id)
        if product is None:
            machine.output("Invalid product")
            return
        if product["stock"] == 0:
            machine.output("Product out of stock")
            machine.set_state(machine.out_of_stock_state)
            return
        if machine.balance < product["price"]:
            machine.output(f"Insufficient funds. Need {product['price']:.2f}")
            return

        machine.balance -= product["price"]
        product["stock"] -= 1
        machine.output(f"Dispensing {product['name']}. Change: {machine.balance:.2f}")
        machine.balance = 0.0

        any_stock = any(p["stock"] > 0 for p in machine.products.values())
        machine.set_state(machine.idle_state if any_stock else machine.out_of_stock_state)

    def cancel(self, machine: "VendingMachine") -> None:
        machine.output(f"Returning {machine.balance:.2f}")
        machine.balance = 0.0
        machine.set_state(machine.idle_state)

    def refill(self, machine: "VendingMachine", product_id: str, qty: int) -> None:
        machine.output("Cannot refill while transaction is in progress")


class OutOfStockState(VendingMachineState):

    def insert_coin(self, machine: "VendingMachine", amount: float) -> None:
        machine.output(f"Out of stock. Returning {amount}")

    def select_product(self, machine: "VendingMachine", product_id: str) -> None:
        machine.output("Out of stock")

    def cancel(self, machine: "VendingMachine") -> None:
        if machine.balance > 0:
            machine.output(f"Returning {machine.balance:.2f}")
            machine.balance = 0.0
        machine.set_state(machine.idle_state)

    def refill(self, machine: "VendingMachine", product_id: str, qty: int) -> None:
        if product_id in machine.products:
            machine.products[product_id]["stock"] += qty
            machine.output(f"Refilled {product_id}: +{qty} units")
            machine.set_state(machine.idle_state)




class MaintenanceModeState(VendingMachineState):


    def insert_coin(self, machine: "VendingMachine", amount: float) -> None:
        machine.output(f"Machine is under maintenance. Returning {amount}")

    def select_product(self, machine: "VendingMachine", product_id: str) -> None:
        machine.output("Machine is under maintenance")

    def cancel(self, machine: "VendingMachine") -> None:
        machine.output("Machine is under maintenance")

    def refill(self, machine: "VendingMachine", product_id: str, qty: int) -> None:
        if product_id in machine.products:
            machine.products[product_id]["stock"] += qty
            machine.output(f"[Maintenance] Refilled {product_id}: +{qty}")




class VendingMachine:


    def __init__(self, products: Dict[str, dict]):
        self.products = products
        self.balance: float = 0.0
        self._messages: list = []

        self.idle_state = IdleState()
        self.has_money_state = HasMoneyState()
        self.out_of_stock_state = OutOfStockState()
        self.maintenance_state = MaintenanceModeState()

        self._current_state: VendingMachineState = self.idle_state
        self._pre_maintenance_state: Optional[VendingMachineState] = None

    def set_state(self, state: VendingMachineState) -> None:
        self._current_state = state

    def output(self, message: str) -> None:
        self._messages.append(message)

    def insert_coin(self, amount: float) -> None:
        self._current_state.insert_coin(self, amount)

    def select_product(self, product_id: str) -> None:
        self._current_state.select_product(self, product_id)

    def cancel(self) -> None:
        self._current_state.cancel(self)

    def refill(self, product_id: str, qty: int) -> None:
        self._current_state.refill(self, product_id, qty)

    def enter_maintenance(self) -> None:
        self._pre_maintenance_state = self._current_state
        self.set_state(self.maintenance_state)

    def exit_maintenance(self) -> None:
        if self._pre_maintenance_state:
            self.set_state(self._pre_maintenance_state)
            self._pre_maintenance_state = None
        else:
            self.set_state(self.idle_state)

    @property
    def current_state(self) -> type:
        return type(self._current_state)




def make_machine():
    return VendingMachine(products={
        "cola": {"name": "Cola", "price": 1.50, "stock": 2},
        "chips": {"name": "Chips", "price": 2.00, "stock": 0},
    })


class TestIdleState(unittest.TestCase):
    def test_idle_insert_coin_transitions_to_has_money(self):
        m = make_machine()
        m.insert_coin(1.0)
        self.assertIs(m.current_state, HasMoneyState)
        self.assertEqual(m.balance, 1.0)

    def test_idle_select_product_stays_idle(self):
        m = make_machine()
        m.select_product("cola")
        self.assertIs(m.current_state, IdleState)
        self.assertIn("insert money", m._messages[-1])

    def test_idle_cancel_stays_idle(self):
        m = make_machine()
        m.cancel()
        self.assertIs(m.current_state, IdleState)

    def test_idle_refill_updates_stock(self):
        m = make_machine()
        m.refill("chips", 5)
        self.assertEqual(m.products["chips"]["stock"], 5)


class TestHasMoneyState(unittest.TestCase):
    def test_add_more_coins_stays_has_money(self):
        m = make_machine()
        m.insert_coin(1.0)
        m.insert_coin(0.5)
        self.assertIs(m.current_state, HasMoneyState)
        self.assertEqual(m.balance, 1.5)

    def test_successful_purchase_transitions_to_idle(self):
        m = make_machine()
        m.insert_coin(2.0)
        m.select_product("cola")
        self.assertIs(m.current_state, IdleState)
        self.assertEqual(m.balance, 0.0)
        self.assertEqual(m.products["cola"]["stock"], 1)

    def test_insufficient_funds_stays_has_money(self):
        m = make_machine()
        m.insert_coin(0.5)
        m.select_product("cola")
        self.assertIs(m.current_state, HasMoneyState)

    def test_cancel_returns_money_and_goes_idle(self):
        m = make_machine()
        m.insert_coin(1.0)
        m.cancel()
        self.assertIs(m.current_state, IdleState)
        self.assertEqual(m.balance, 0.0)

    def test_out_of_stock_product_transitions_to_out_of_stock(self):
        m = make_machine()
        m.insert_coin(3.0)
        m.select_product("chips")
        self.assertIs(m.current_state, OutOfStockState)

    def test_last_item_purchase_transitions_to_out_of_stock(self):
        m = make_machine()
        m.products["cola"]["stock"] = 1
        m.insert_coin(2.0)
        m.select_product("cola")
        self.assertIs(m.current_state, OutOfStockState)


class TestOutOfStockState(unittest.TestCase):
    def test_insert_coin_returned(self):
        m = make_machine()
        m.set_state(m.out_of_stock_state)
        m.insert_coin(1.0)
        self.assertIn("Returning", m._messages[-1])

    def test_refill_transitions_to_idle(self):
        m = make_machine()
        m.set_state(m.out_of_stock_state)
        m.refill("cola", 3)
        self.assertIs(m.current_state, IdleState)

    def test_cancel_transitions_to_idle(self):
        m = make_machine()
        m.set_state(m.out_of_stock_state)
        m.cancel()
        self.assertIs(m.current_state, IdleState)


class TestMaintenanceMode(unittest.TestCase):
    def test_enter_maintenance_blocks_operations(self):
        m = make_machine()
        m.enter_maintenance()
        self.assertIs(m.current_state, MaintenanceModeState)
        m.insert_coin(1.0)
        self.assertIn("maintenance", m._messages[-1])

    def test_exit_maintenance_restores_previous_state(self):
        m = make_machine()
        m.insert_coin(1.0)
        self.assertIs(m.current_state, HasMoneyState)
        m.enter_maintenance()
        m.exit_maintenance()
        self.assertIs(m.current_state, HasMoneyState)

    def test_maintenance_refill_works(self):
        m = make_machine()
        m.enter_maintenance()
        m.refill("chips", 10)
        self.assertEqual(m.products["chips"]["stock"], 10)

    def test_ocp_no_existing_state_modified(self):
        import inspect
        for cls in [IdleState, HasMoneyState, OutOfStockState]:
            src = inspect.getsource(cls)
            self.assertNotIn("maintenance", src.lower(),
                             f"{cls.__name__} не должен содержать упоминание maintenance")


if __name__ == "__main__":
    unittest.main(verbosity=2)
