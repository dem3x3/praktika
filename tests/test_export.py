import json

import pytest

from data_export import export_orders, import_orders
from database import Database
from models import Customer, Order, OrderItem


def seed(db: Database) -> None:
    customer_id = db.create_customer(Customer(name="Иван", phone="+7", address="Москва"))
    db.create_order(
        Order(
            customer_id=customer_id,
            order_date="2025-04-20",
            status="новый",
            items=[OrderItem(product_name="Пицца", quantity=2, price=750)],
        )
    )


def test_json_export_import(tmp_path) -> None:
    source = Database(tmp_path / "source.db")
    seed(source)
    file_path = tmp_path / "orders.json"

    export_orders(source, str(file_path))
    target = Database(tmp_path / "target.db")
    result = import_orders(target, str(file_path))
    repeated = import_orders(target, str(file_path))

    assert result == {"customers_created": 1, "orders_created": 1, "orders_skipped": 0}
    assert repeated == {"customers_created": 0, "orders_created": 0, "orders_skipped": 1}
    assert len(target.list_customers()) == 1
    assert len(target.list_orders()) == 1


def test_xml_export_import(tmp_path) -> None:
    source = Database(tmp_path / "source.db")
    seed(source)
    file_path = tmp_path / "orders.xml"

    export_orders(source, str(file_path))
    target = Database(tmp_path / "target.db")
    result = import_orders(target, str(file_path))

    assert result["customers_created"] == 1
    assert result["orders_created"] == 1
    assert target.list_orders()[0].total == 1500


def test_import_rejects_invalid_data(tmp_path) -> None:
    file_path = tmp_path / "bad.json"
    file_path.write_text(
        json.dumps(
            {
                "customers": [{"id": 1, "name": "Иван"}],
                "orders": [
                    {
                        "id": 1,
                        "customer_id": 1,
                        "order_date": "2025-04-20",
                        "status": "ошибка",
                        "total": 500,
                        "items": [{"product_name": "Пицца", "quantity": 1, "price": 500}],
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        import_orders(Database(tmp_path / "delivery.db"), str(file_path))
