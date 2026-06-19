import pytest

from models import Customer, Order, OrderItem


def test_order_calculates_total() -> None:
    order = Order(
        customer_id=1,
        order_date="2025-04-20",
        status="новый",
        items=[
            OrderItem(product_name="Пицца", quantity=2, price=750),
            OrderItem(product_name="Сок", quantity=1, price=120),
        ],
    )

    assert order.total == 1620


def test_order_rejects_invalid_status() -> None:
    with pytest.raises(ValueError):
        Order(
            customer_id=1,
            order_date="2025-04-20",
            status="ошибка",
            items=[OrderItem(product_name="Пицца", quantity=1, price=500)],
        )


def test_order_rejects_wrong_total() -> None:
    with pytest.raises(ValueError):
        Order(
            customer_id=1,
            order_date="2025-04-20",
            status="новый",
            total=100,
            items=[OrderItem(product_name="Пицца", quantity=1, price=500)],
        )


def test_customer_rejects_empty_name() -> None:
    with pytest.raises(ValueError):
        Customer(name=" ")
