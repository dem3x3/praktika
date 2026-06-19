import calendar
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from models import Customer, Order, OrderItem, STATUSES


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "delivery.db"


class Database:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def _connection(self):
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        statuses = ", ".join(f"'{status}'" for status in STATUSES)
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT,
                    address TEXT
                )
                """
            )
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
                    order_date TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ({statuses})),
                    total REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                    product_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    price REAL NOT NULL CHECK(price >= 0)
                )
                """
            )

    def create_customer(self, customer: Customer, preserve_id: bool = False) -> int:
        customer = customer if isinstance(customer, Customer) else Customer.from_dict(customer)
        with self._connection() as conn:
            try:
                if preserve_id and customer.id is not None:
                    cursor = conn.execute(
                        "INSERT INTO customers (id, name, phone, address) VALUES (?, ?, ?, ?)",
                        (customer.id, customer.name, customer.phone, customer.address),
                    )
                else:
                    cursor = conn.execute(
                        "INSERT INTO customers (name, phone, address) VALUES (?, ?, ?)",
                        (customer.name, customer.phone, customer.address),
                    )
            except sqlite3.IntegrityError as exc:
                raise ValueError(str(exc)) from exc
        return int(cursor.lastrowid if cursor.lastrowid else customer.id)

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        customer_id = int(customer_id)
        with self._connection() as conn:
            row = conn.execute(
                "SELECT id, name, phone, address FROM customers WHERE id = ?",
                (customer_id,),
            ).fetchone()
        return self._customer_from_row(row) if row else None

    def list_customers(self) -> List[Customer]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT id, name, phone, address FROM customers ORDER BY name, id"
            ).fetchall()
        return [self._customer_from_row(row) for row in rows]

    def update_customer(self, customer: Customer) -> bool:
        if customer.id is None:
            raise ValueError("customer id is required")
        customer = customer if isinstance(customer, Customer) else Customer.from_dict(customer)
        with self._connection() as conn:
            cursor = conn.execute(
                "UPDATE customers SET name = ?, phone = ?, address = ? WHERE id = ?",
                (customer.name, customer.phone, customer.address, customer.id),
            )
        return cursor.rowcount > 0

    def delete_customer(self, customer_id: int) -> bool:
        if self._customer_has_orders(customer_id):
            raise ValueError("customer cannot be deleted while orders exist")
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        return cursor.rowcount > 0

    def create_order(self, order: Order, preserve_id: bool = False) -> int:
        order = order if isinstance(order, Order) else Order.from_dict(order)
        if self.get_customer(order.customer_id) is None:
            raise ValueError("customer does not exist")
        with self._connection() as conn:
            try:
                if preserve_id and order.id is not None:
                    cursor = conn.execute(
                        """
                        INSERT INTO orders (id, customer_id, order_date, status, total)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (order.id, order.customer_id, order.order_date, order.status, order.total),
                    )
                else:
                    cursor = conn.execute(
                        """
                        INSERT INTO orders (customer_id, order_date, status, total)
                        VALUES (?, ?, ?, ?)
                        """,
                        (order.customer_id, order.order_date, order.status, order.total),
                    )
                order_id = int(cursor.lastrowid if cursor.lastrowid else order.id)
                self._insert_items(conn, order_id, order.items)
            except sqlite3.IntegrityError as exc:
                raise ValueError(str(exc)) from exc
        return order_id

    def get_order(self, order_id: int) -> Optional[Order]:
        order_id = int(order_id)
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT id, customer_id, order_date, status, total
                FROM orders
                WHERE id = ?
                """,
                (order_id,),
            ).fetchone()
            if row is None:
                return None
            items = self._items_for_order(conn, order_id)
        return self._order_from_row(row, items)

    def list_orders(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Order]:
        query = """
            SELECT id, customer_id, order_date, status, total
            FROM orders
            WHERE 1 = 1
        """
        params: List[Any] = []
        if status:
            self._validate_status(status)
            query += " AND status = ?"
            params.append(status)
        if date_from:
            self._validate_date(date_from)
            query += " AND order_date >= ?"
            params.append(date_from)
        if date_to:
            self._validate_date(date_to)
            query += " AND order_date <= ?"
            params.append(date_to)
        query += " ORDER BY order_date DESC, id DESC"
        with self._connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                self._order_from_row(row, self._items_for_order(conn, int(row["id"])))
                for row in rows
            ]

    def list_orders_detailed(
        self,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        result = []
        for order in self.list_orders(status=status, date_from=date_from, date_to=date_to):
            customer = self.get_customer(order.customer_id)
            data = order.to_dict()
            data["customer_name"] = customer.name if customer else ""
            result.append(data)
        return result

    def update_order(self, order: Order) -> bool:
        if order.id is None:
            raise ValueError("order id is required")
        order = order if isinstance(order, Order) else Order.from_dict(order)
        if self.get_customer(order.customer_id) is None:
            raise ValueError("customer does not exist")
        if self.get_order(order.id) is None:
            return False
        with self._connection() as conn:
            conn.execute(
                """
                UPDATE orders
                SET customer_id = ?, order_date = ?, status = ?, total = ?
                WHERE id = ?
                """,
                (order.customer_id, order.order_date, order.status, order.total, order.id),
            )
            conn.execute("DELETE FROM order_items WHERE order_id = ?", (order.id,))
            self._insert_items(conn, order.id, order.items)
        return True

    def delete_order(self, order_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
        return cursor.rowcount > 0

    def orders_by_status(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Dict[str, int]:
        query = "SELECT status, COUNT(*) AS count FROM orders WHERE 1 = 1"
        params = self._date_range_params(date_from, date_to)
        query += params[0]
        query += " GROUP BY status"
        counts = {status: 0 for status in STATUSES}
        with self._connection() as conn:
            for row in conn.execute(query, params[1]).fetchall():
                counts[row["status"]] = int(row["count"])
        return counts

    def top_customers_by_sum(
        self,
        limit: int = 3,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT c.id, c.name, COALESCE(SUM(o.total), 0) AS total
            FROM customers c
            JOIN orders o ON o.customer_id = c.id
            WHERE o.status != 'отменён'
        """
        range_sql, params = self._date_range_params(date_from, date_to)
        query += range_sql
        query += """
            GROUP BY c.id, c.name
            ORDER BY total DESC, c.name ASC
            LIMIT ?
        """
        params.append(limit)
        with self._connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {"customer_id": int(row["id"]), "name": row["name"], "total": round(float(row["total"]), 2)}
            for row in rows
        ]

    def revenue_for_range(self, date_from: str, date_to: str) -> float:
        self._validate_date(date_from)
        self._validate_date(date_to)
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(total), 0) AS revenue
                FROM orders
                WHERE order_date >= ? AND order_date <= ? AND status != 'отменён'
                """,
                (date_from, date_to),
            ).fetchone()
        return round(float(row["revenue"]), 2)

    def revenue_for_period(self, period: str, today: Optional[date] = None) -> float:
        date_from, date_to = date_range_for_period(period, today=today)
        return self.revenue_for_range(date_from, date_to)

    def report(self, period: str, today: Optional[date] = None) -> Dict[str, Any]:
        date_from, date_to = date_range_for_period(period, today=today)
        return {
            "period": period,
            "date_from": date_from,
            "date_to": date_to,
            "orders_by_status": self.orders_by_status(date_from, date_to),
            "top_customers": self.top_customers_by_sum(date_from=date_from, date_to=date_to),
            "revenue": self.revenue_for_range(date_from, date_to),
        }

    def export_payload(self) -> Dict[str, Any]:
        return {
            "customers": [customer.to_dict() for customer in self.list_customers()],
            "orders": [order.to_dict() for order in self.list_orders()],
        }

    def _customer_has_orders(self, customer_id: int) -> bool:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS count FROM orders WHERE customer_id = ?",
                (customer_id,),
            ).fetchone()
        return int(row["count"]) > 0

    def _insert_items(
        self,
        conn: sqlite3.Connection,
        order_id: int,
        items: List[OrderItem],
    ) -> None:
        conn.executemany(
            """
            INSERT INTO order_items (order_id, product_name, quantity, price)
            VALUES (?, ?, ?, ?)
            """,
            [(order_id, item.product_name, item.quantity, item.price) for item in items],
        )

    def _items_for_order(self, conn: sqlite3.Connection, order_id: int) -> List[OrderItem]:
        rows = conn.execute(
            """
            SELECT id, product_name, quantity, price
            FROM order_items
            WHERE order_id = ?
            ORDER BY id
            """,
            (order_id,),
        ).fetchall()
        return [
            OrderItem(
                id=row["id"],
                product_name=row["product_name"],
                quantity=row["quantity"],
                price=row["price"],
            )
            for row in rows
        ]

    def _customer_from_row(self, row: sqlite3.Row) -> Customer:
        return Customer(
            id=row["id"],
            name=row["name"],
            phone=row["phone"] or "",
            address=row["address"] or "",
        )

    def _order_from_row(self, row: sqlite3.Row, items: List[OrderItem]) -> Order:
        return Order(
            id=row["id"],
            customer_id=row["customer_id"],
            order_date=row["order_date"],
            status=row["status"],
            total=row["total"],
            items=items,
        )

    def _validate_status(self, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(STATUSES)}")

    def _validate_date(self, value: str) -> None:
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("date must use YYYY-MM-DD format") from exc

    def _date_range_params(
        self,
        date_from: Optional[str],
        date_to: Optional[str],
    ) -> Tuple[str, List[Any]]:
        query = ""
        params: List[Any] = []
        if date_from:
            self._validate_date(date_from)
            query += " AND order_date >= ?"
            params.append(date_from)
        if date_to:
            self._validate_date(date_to)
            query += " AND order_date <= ?"
            params.append(date_to)
        return query, params


def date_range_for_period(period: str, today: Optional[date] = None) -> Tuple[str, str]:
    current = today or date.today()
    if isinstance(current, str):
        current = date.fromisoformat(current)
    if period == "day":
        start = end = current
    elif period == "week":
        start = current - timedelta(days=current.weekday())
        end = start + timedelta(days=6)
    elif period == "month":
        start = current.replace(day=1)
        end = current.replace(day=calendar.monthrange(current.year, current.month)[1])
    else:
        raise ValueError("period must be day, week or month")
    return start.isoformat(), end.isoformat()
