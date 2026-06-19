import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

from database import Database
from models import Customer, Order, OrderItem


def export_orders(db: Database, file_path: str) -> Path:
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = db.export_payload()
    if path.suffix.lower() == ".json":
        _export_json(payload, path)
    elif path.suffix.lower() == ".xml":
        _export_xml(payload, path)
    else:
        raise ValueError("export file must have .json or .xml extension")
    return path


def import_orders(db: Database, file_path: str) -> Dict[str, int]:
    payload = load_payload(file_path)
    customers, orders = _models_from_payload(payload)
    customer_map, customers_created = _import_customers(db, customers)
    orders_created = 0
    orders_skipped = 0
    for order in orders:
        customer_id = customer_map.get(order.customer_id)
        if customer_id is None and db.get_customer(order.customer_id) is not None:
            customer_id = order.customer_id
        if customer_id is None:
            raise ValueError(f"customer {order.customer_id} does not exist")
        mapped_order = Order(
            id=order.id,
            customer_id=customer_id,
            order_date=order.order_date,
            status=order.status,
            total=order.total,
            items=[OrderItem.from_dict(item.to_dict()) for item in order.items],
        )
        existing = db.get_order(mapped_order.id) if mapped_order.id is not None else None
        if existing and _same_order(existing, mapped_order):
            orders_skipped += 1
            continue
        preserve_id = mapped_order.id is not None and existing is None
        if not preserve_id:
            mapped_order.id = None
        db.create_order(mapped_order, preserve_id=preserve_id)
        orders_created += 1
    return {
        "customers_created": customers_created,
        "orders_created": orders_created,
        "orders_skipped": orders_skipped,
    }


def load_payload(file_path: str) -> Dict[str, Any]:
    path = Path(file_path)
    if not path.exists():
        raise ValueError("import file does not exist")
    if path.suffix.lower() == ".json":
        with path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    elif path.suffix.lower() == ".xml":
        payload = _load_xml(path)
    else:
        raise ValueError("import file must have .json or .xml extension")
    if not isinstance(payload, dict):
        raise ValueError("import data must be an object")
    return payload


def _export_json(payload: Dict[str, Any], path: Path) -> None:
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)


def _export_xml(payload: Dict[str, Any], path: Path) -> None:
    root = ET.Element("delivery")
    customers_el = ET.SubElement(root, "customers")
    for customer in payload["customers"]:
        customer_el = ET.SubElement(customers_el, "customer", {"id": str(customer["id"])})
        _sub_text(customer_el, "name", customer["name"])
        _sub_text(customer_el, "phone", customer.get("phone", ""))
        _sub_text(customer_el, "address", customer.get("address", ""))
    orders_el = ET.SubElement(root, "orders")
    for order in payload["orders"]:
        attrs = {
            "id": str(order["id"]),
            "customer_id": str(order["customer_id"]),
            "order_date": order["order_date"],
            "status": order["status"],
            "total": str(order["total"]),
        }
        order_el = ET.SubElement(orders_el, "order", attrs)
        items_el = ET.SubElement(order_el, "items")
        for item in order["items"]:
            item_attrs = {
                "product_name": item["product_name"],
                "quantity": str(item["quantity"]),
                "price": str(item["price"]),
            }
            if item.get("id") is not None:
                item_attrs["id"] = str(item["id"])
            ET.SubElement(items_el, "item", item_attrs)
    tree = ET.ElementTree(root)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def _load_xml(path: Path) -> Dict[str, Any]:
    root = ET.parse(path).getroot()
    if root.tag != "delivery":
        raise ValueError("XML root must be delivery")
    customers = []
    for element in root.findall("./customers/customer"):
        customers.append(
            {
                "id": _optional_int(element.get("id")),
                "name": _child_text(element, "name"),
                "phone": _child_text(element, "phone"),
                "address": _child_text(element, "address"),
            }
        )
    orders = []
    for element in root.findall("./orders/order"):
        items = []
        for item_el in element.findall("./items/item"):
            items.append(
                {
                    "id": _optional_int(item_el.get("id")),
                    "product_name": item_el.get("product_name"),
                    "quantity": item_el.get("quantity"),
                    "price": item_el.get("price"),
                }
            )
        orders.append(
            {
                "id": _optional_int(element.get("id")),
                "customer_id": element.get("customer_id"),
                "order_date": element.get("order_date"),
                "status": element.get("status"),
                "total": element.get("total"),
                "items": items,
            }
        )
    return {"customers": customers, "orders": orders}


def _models_from_payload(payload: Dict[str, Any]) -> Tuple[List[Customer], List[Order]]:
    raw_customers = payload.get("customers", [])
    raw_orders = payload.get("orders")
    if not isinstance(raw_customers, list):
        raise ValueError("customers must be a list")
    if not isinstance(raw_orders, list):
        raise ValueError("orders must be a list")
    customers = [Customer.from_dict(raw) for raw in raw_customers]
    for customer in customers:
        if customer.id is None:
            raise ValueError("imported customers must have ids")
    customer_ids = [customer.id for customer in customers]
    if len(customer_ids) != len(set(customer_ids)):
        raise ValueError("customer ids must be unique")
    orders = [Order.from_dict(raw) for raw in raw_orders]
    order_ids = [order.id for order in orders if order.id is not None]
    if len(order_ids) != len(set(order_ids)):
        raise ValueError("order ids must be unique")
    return customers, orders


def _import_customers(db: Database, customers: List[Customer]) -> Tuple[Dict[int, int], int]:
    customer_map: Dict[int, int] = {}
    created = 0
    for customer in customers:
        existing = db.get_customer(customer.id)
        if existing and _same_customer(existing, customer):
            customer_map[customer.id] = existing.id
            continue
        match = _find_matching_customer(db, customer)
        if match:
            customer_map[customer.id] = match.id
            continue
        preserve_id = existing is None
        customer_to_save = Customer(
            id=customer.id if preserve_id else None,
            name=customer.name,
            phone=customer.phone,
            address=customer.address,
        )
        new_id = db.create_customer(customer_to_save, preserve_id=preserve_id)
        customer_map[customer.id] = new_id
        created += 1
    return customer_map, created


def _find_matching_customer(db: Database, customer: Customer) -> Customer:
    for existing in db.list_customers():
        if _same_customer(existing, customer):
            return existing
    return None


def _same_customer(left: Customer, right: Customer) -> bool:
    return (
        left.name == right.name
        and left.phone == right.phone
        and left.address == right.address
    )


def _same_order(left: Order, right: Order) -> bool:
    return (
        left.customer_id == right.customer_id
        and left.order_date == right.order_date
        and left.status == right.status
        and abs(left.total - right.total) <= 0.01
        and _items_key(left.items) == _items_key(right.items)
    )


def _items_key(items: List[OrderItem]) -> List[Tuple[str, int, float]]:
    return [(item.product_name, item.quantity, round(item.price, 2)) for item in items]


def _sub_text(parent: ET.Element, name: str, value: Any) -> None:
    element = ET.SubElement(parent, name)
    element.text = "" if value is None else str(value)


def _child_text(parent: ET.Element, name: str) -> str:
    child = parent.find(name)
    return "" if child is None or child.text is None else child.text


def _optional_int(value: Any) -> Any:
    return None if value in (None, "") else int(value)
