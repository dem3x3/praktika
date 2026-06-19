from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional


STATUSES = ("новый", "в доставке", "выполнен", "отменён")


def _text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _optional_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _positive_int(value: Any, field_name: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a positive integer") from exc
    if number <= 0:
        raise ValueError(f"{field_name} must be a positive integer")
    return number


def _non_negative_float(value: Any, field_name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a non-negative number") from exc
    if number < 0:
        raise ValueError(f"{field_name} must be a non-negative number")
    return number


def _iso_date(value: Any, field_name: str = "order_date") -> str:
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be an ISO date")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO date") from exc
    return value


@dataclass
class Customer:
    name: str
    phone: str = ""
    address: str = ""
    id: Optional[int] = None

    def __post_init__(self) -> None:
        self.name = _text(self.name, "name")
        self.phone = _optional_text(self.phone)
        self.address = _optional_text(self.address)
        if self.id is not None:
            self.id = _positive_int(self.id, "id")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "address": self.address,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Customer":
        try:
            return cls(
                id=data.get("id"),
                name=data["name"],
                phone=data.get("phone", ""),
                address=data.get("address", ""),
            )
        except KeyError as exc:
            raise ValueError(f"missing customer field: {exc.args[0]}") from exc


@dataclass
class OrderItem:
    product_name: str
    quantity: int
    price: float
    id: Optional[int] = None

    def __post_init__(self) -> None:
        self.product_name = _text(self.product_name, "product_name")
        self.quantity = _positive_int(self.quantity, "quantity")
        self.price = _non_negative_float(self.price, "price")
        if self.id is not None:
            self.id = _positive_int(self.id, "id")

    @property
    def total(self) -> float:
        return round(self.quantity * self.price, 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "price": self.price,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OrderItem":
        try:
            return cls(
                id=data.get("id"),
                product_name=data["product_name"],
                quantity=data["quantity"],
                price=data["price"],
            )
        except KeyError as exc:
            raise ValueError(f"missing order item field: {exc.args[0]}") from exc


@dataclass
class Order:
    customer_id: int
    order_date: str
    status: str
    items: List[OrderItem] = field(default_factory=list)
    id: Optional[int] = None
    total: Optional[float] = None

    def __post_init__(self) -> None:
        self.customer_id = _positive_int(self.customer_id, "customer_id")
        self.order_date = _iso_date(self.order_date)
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
        self.items = [
            item if isinstance(item, OrderItem) else OrderItem.from_dict(item)
            for item in self.items
        ]
        if not self.items:
            raise ValueError("order must contain at least one item")
        expected_total = self.calculate_total()
        if self.total is None:
            self.total = expected_total
        else:
            self.total = _non_negative_float(self.total, "total")
            if abs(self.total - expected_total) > 0.01:
                raise ValueError("total does not match order items")
        if self.id is not None:
            self.id = _positive_int(self.id, "id")

    def calculate_total(self) -> float:
        return round(sum(item.total for item in self.items), 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "order_date": self.order_date,
            "status": self.status,
            "total": self.total,
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Order":
        try:
            return cls(
                id=data.get("id"),
                customer_id=data["customer_id"],
                order_date=data["order_date"],
                status=data["status"],
                total=data.get("total"),
                items=data.get("items", []),
            )
        except KeyError as exc:
            raise ValueError(f"missing order field: {exc.args[0]}") from exc
