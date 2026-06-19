import pytest

from database import Database, date_range_for_period
from models import Customer, Order, OrderItem


def test_customer_and_order_crud(tmp_path) -> None:
    db = Database(tmp_path / "delivery.db")
    customer_id = db.create_customer(Customer(name="Иван", phone="+7", address="Москва"))
    order_id = db.create_order(
        Order(
            customer_id=customer_id,
            order_date="2025-04-20",
            status="новый",
            items=[OrderItem(product_name="Пицца", quantity=2, price=750)],
        )
    )

    order = db.get_order(order_id)
    assert order.total == 1500
    assert len(db.list_orders(status="новый")) == 1
    with pytest.raises(ValueError):
        db.delete_customer(customer_id)

    db.update_order(
        Order(
            id=order_id,
            customer_id=customer_id,
            order_date="2025-04-20",
            status="выполнен",
            items=[OrderItem(product_name="Пицца", quantity=2, price=750)],
        )
    )

    assert db.orders_by_status()["выполнен"] == 1
    assert db.revenue_for_range("2025-04-01", "2025-04-30") == 1500
    assert db.top_customers_by_sum()[0]["customer_id"] == customer_id
    assert db.delete_order(order_id) is True
    assert db.delete_customer(customer_id) is True


def test_filters_and_cancelled_orders_are_not_revenue(tmp_path) -> None:
    db = Database(tmp_path / "delivery.db")
    customer_id = db.create_customer(Customer(name="Анна"))
    db.create_order(
        Order(
            customer_id=customer_id,
            order_date="2025-04-20",
            status="отменён",
            items=[OrderItem(product_name="Роллы", quantity=1, price=900)],
        )
    )

    assert len(db.list_orders(date_from="2025-04-01", date_to="2025-04-30")) == 1
    assert db.revenue_for_range("2025-04-01", "2025-04-30") == 0
    assert db.top_customers_by_sum() == []


def test_date_range_for_period() -> None:
    assert date_range_for_period("day", today="2025-04-20") == ("2025-04-20", "2025-04-20")
    assert date_range_for_period("month", today="2025-04-20") == ("2025-04-01", "2025-04-30")
