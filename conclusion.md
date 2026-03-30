

### До рефакторинга

Исходный код был слабо пригоден для тестирования по следующим причинам:
Один класс выполнял множество задач (God Object), нарушая принцип единственной ответственности.
Присутствовали жёсткие зависимости на БД и SMTP, что мешало изолированному тестированию.
Методы были слишком большими и сложными для написания unit-тестов.
Отсутствовала возможность проверки логики без запуска всей системы.

Например, метод `create_order` одновременно:
Валидировал данные пользователя и товаров
Считал стоимость заказа
Обновлял склад
Сохранял заказ в БД
Отправлял уведомление по email

Это делало невозможным корректное модульное тестирование.

---

### После рефакторинга

Код был разделён на независимые компоненты с чёткими зонами ответственности:
`Validator` — проверка пользователя и товаров
`PriceCalculator` — расчёт стоимости заказа с применением стратегий скидок
`InventoryService` — управление запасами
`Repository` — работа с базой данных
`NotificationService` — отправка уведомлений
`DiscountStrategy` — различные стратегии скидок (Strategy Pattern)

Такой подход позволил писать тесты для каждого компонента отдельно, без зависимости от внешних сервисов.

---

### Примеры тестов

**Тест расчёта стоимости:**

```python
def test_price_calculation():
    calculator = PriceCalculator(tax_rate=0.1, discount_strategy=NoDiscount())
    inventory = {'item1': {'price': 100}}
    items = {'item1': 2}

    total = calculator.calculate(items, inventory)

    assert total == 220  # 2 * 100 * 1.1

def test_discount_strategy():
    strategy = Save10Strategy()
    result = strategy.apply(100)

    assert result == 90


from unittest.mock import Mock

def test_order_creation():
    repo = Mock()
    notifier = Mock()
    calculator = Mock()
    validator = Mock()
    inventory_service = Mock()

    manager = OrderManager(
        validator=validator,
        inventory_service=inventory_service,
        repo=repo,
        notifier=notifier,
        calculator=calculator
    )

    manager.create_order("user1", {"item1": 1})

    repo.save.assert_called()
    notifier.notify.assert_called()
    calculator.calculate.assert_called()
    validator.validate_user.assert_called()
    inventory_service.update_stock.assert_called()