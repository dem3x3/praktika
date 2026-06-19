import json
import runpy
import sys
from pathlib import Path

import pytest

from database import Database
from models import Customer, Order, OrderItem


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DELIVERY_SCRIPT = PROJECT_ROOT / "delivery.py"


def run_delivery(monkeypatch, tmp_path, args):
    db_path = tmp_path / "cli.db"
    monkeypatch.setattr(sys, "argv", ["delivery.py", "--db", str(db_path)] + args)
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(DELIVERY_SCRIPT), run_name="__main__")
    assert exc.value.code == 0
    return db_path


def test_delivery_entrypoint_report(monkeypatch, tmp_path, capsys) -> None:
    run_delivery(monkeypatch, tmp_path, ["report", "--period", "month"])

    output = json.loads(capsys.readouterr().out)
    assert output["period"] == "month"
    assert set(output["orders_by_status"]) == {"новый", "в доставке", "выполнен", "отменён"}


def test_cli_customer_crud(monkeypatch, tmp_path, capsys) -> None:
    db_path = run_delivery(
        monkeypatch,
        tmp_path,
        [
            "customers",
            "add",
            "--name",
            "Иван",
            "--phone",
            "+79990000000",
            "--address",
            "Москва",
        ],
    )
    assert "Клиент создан: 1" in capsys.readouterr().out

    run_delivery(monkeypatch, tmp_path, ["customers", "list"])
    customers = json.loads(capsys.readouterr().out)
    assert customers[0]["name"] == "Иван"

    run_delivery(monkeypatch, tmp_path, ["customers", "update", "1", "--phone", "+79991112233"])
    assert "Клиент обновлён" in capsys.readouterr().out

    run_delivery(monkeypatch, tmp_path, ["customers", "delete", "1"])
    assert "Клиент удалён" in capsys.readouterr().out
    assert Database(db_path).list_customers() == []


def test_cli_order_crud_and_filters(monkeypatch, tmp_path, capsys) -> None:
    run_delivery(monkeypatch, tmp_path, ["customers", "add", "--name", "Анна"])
    capsys.readouterr()

    run_delivery(
        monkeypatch,
        tmp_path,
        [
            "orders",
            "add",
            "--customer-id",
            "1",
            "--date",
            "2025-04-20",
            "--status",
            "новый",
            "--item",
            "Пицца:2:750",
        ],
    )
    assert "Заказ создан: 1" in capsys.readouterr().out

    run_delivery(
        monkeypatch,
        tmp_path,
        [
            "orders",
            "add",
            "--customer-id",
            "1",
            "--date",
            "2025-05-05",
            "--status",
            "в доставке",
            "--item",
            "Сок:1:120",
        ],
    )
    capsys.readouterr()

    run_delivery(
        monkeypatch,
        tmp_path,
        [
            "orders",
            "list",
            "--status",
            "новый",
            "--date-from",
            "2025-04-01",
            "--date-to",
            "2025-04-30",
        ],
    )
    filtered = json.loads(capsys.readouterr().out)
    assert len(filtered) == 1
    assert filtered[0]["status"] == "новый"
    assert filtered[0]["order_date"] == "2025-04-20"

    run_delivery(monkeypatch, tmp_path, ["orders", "update", "1", "--status", "выполнен"])
    assert "Заказ обновлён" in capsys.readouterr().out

    run_delivery(monkeypatch, tmp_path, ["orders", "delete", "1"])
    assert "Заказ удалён" in capsys.readouterr().out

    run_delivery(monkeypatch, tmp_path, ["orders", "list"])
    orders = json.loads(capsys.readouterr().out)
    assert len(orders) == 1
    assert orders[0]["status"] == "в доставке"


def test_cli_export_import_json_and_xml(monkeypatch, tmp_path, capsys) -> None:
    source_db = tmp_path / "source.db"
    db = Database(source_db)
    customer_id = db.create_customer(Customer(name="Иван", phone="+7", address="Москва"))
    db.create_order(
        Order(
            customer_id=customer_id,
            order_date="2025-04-20",
            status="новый",
            items=[OrderItem(product_name="Пицца", quantity=2, price=750)],
        )
    )

    json_file = tmp_path / "orders.json"
    xml_file = tmp_path / "orders.xml"
    monkeypatch.setattr(sys, "argv", ["delivery.py", "--db", str(source_db), "export", "--file", str(json_file)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(DELIVERY_SCRIPT), run_name="__main__")
    assert exc.value.code == 0
    assert json_file.exists()
    assert "Экспортировано" in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", ["delivery.py", "--db", str(source_db), "export", "--file", str(xml_file)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(DELIVERY_SCRIPT), run_name="__main__")
    assert exc.value.code == 0
    assert xml_file.exists()
    assert "Экспортировано" in capsys.readouterr().out

    imported_json_db = tmp_path / "imported-json.db"
    monkeypatch.setattr(sys, "argv", ["delivery.py", "--db", str(imported_json_db), "import", "--file", str(json_file)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(DELIVERY_SCRIPT), run_name="__main__")
    assert exc.value.code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["orders_created"] == 1

    imported_xml_db = tmp_path / "imported-xml.db"
    monkeypatch.setattr(sys, "argv", ["delivery.py", "--db", str(imported_xml_db), "import", "--file", str(xml_file)])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(DELIVERY_SCRIPT), run_name="__main__")
    assert exc.value.code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["customers_created"] == 1
    assert result["orders_created"] == 1

