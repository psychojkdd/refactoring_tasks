```python
def test_discount_strategy():
    strategy = Save10Strategy()
    result = strategy.apply(100)

    assert result == 90

""mock""
from unittest.mock import Mock

def test_order_creation():
    repo = Mock()
    notifier = Mock()

    manager = OrderManager(
        validator=Mock(),
        inventory_service=Mock(),
        repo=repo,
        notifier=notifier,
        calculator=Mock()
    )

    manager.create_order("user1", {"item1": 1})

    repo.save.assert_called()
    notifier.notify.assert_called()
