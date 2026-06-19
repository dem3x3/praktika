import json
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from database import Database
from logger_config import setup_logging
from models import Customer, Order, OrderItem, STATUSES


logger = setup_logging()


class DeliveryApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.db = Database()
        self.root.title("Быстрая доставка")
        self.root.geometry("980x620")
        self.status_filter = tk.StringVar(value="все")
        self._build_orders_view()
        self.load_orders()

    def _build_orders_view(self) -> None:
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Статус").pack(side="left")
        status_box = ttk.Combobox(
            top,
            textvariable=self.status_filter,
            values=("все",) + STATUSES,
            state="readonly",
            width=18,
        )
        status_box.pack(side="left", padx=8)
        ttk.Button(top, text="Фильтр", command=self.load_orders).pack(side="left")
        ttk.Button(top, text="Клиенты", command=self.open_customers_window).pack(side="left", padx=8)
        ttk.Button(top, text="Показать отчёт", command=self.show_report).pack(side="right")

        columns = ("id", "date", "customer", "status", "total")
        self.orders_tree = ttk.Treeview(self.root, columns=columns, show="headings")
        headings = {
            "id": "ID",
            "date": "Дата",
            "customer": "Клиент",
            "status": "Статус",
            "total": "Сумма",
        }
        widths = {"id": 70, "date": 130, "customer": 320, "status": 160, "total": 120}
        for column in columns:
            self.orders_tree.heading(column, text=headings[column])
            self.orders_tree.column(column, width=widths[column], anchor="w")
        self.orders_tree.pack(fill="both", expand=True, padx=10, pady=6)

        bottom = ttk.Frame(self.root, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Добавить", command=self.add_order).pack(side="left")
        ttk.Button(bottom, text="Редактировать", command=self.edit_order).pack(side="left", padx=8)
        ttk.Button(bottom, text="Удалить", command=self.delete_order).pack(side="left")

    def load_orders(self) -> None:
        for item in self.orders_tree.get_children():
            self.orders_tree.delete(item)
        status = self.status_filter.get()
        status_arg = None if status == "все" else status
        for order in self.db.list_orders_detailed(status=status_arg):
            self.orders_tree.insert(
                "",
                "end",
                values=(
                    order["id"],
                    order["order_date"],
                    order["customer_name"],
                    order["status"],
                    f"{order['total']:.2f}",
                ),
            )

    def selected_order_id(self) -> int:
        selected = self.orders_tree.selection()
        if not selected:
            raise ValueError("выберите заказ")
        return int(self.orders_tree.item(selected[0], "values")[0])

    def add_order(self) -> None:
        self.open_order_form()

    def edit_order(self) -> None:
        try:
            order = self.db.get_order(self.selected_order_id())
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if order:
            self.open_order_form(order)

    def delete_order(self) -> None:
        try:
            order_id = self.selected_order_id()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        if not messagebox.askyesno("Удаление", "Удалить выбранный заказ?"):
            return
        self.db.delete_order(order_id)
        logger.info("order deleted from gui: %s", order_id)
        self.load_orders()

    def open_order_form(self, order: Order = None) -> None:
        customers = self.db.list_customers()
        if not customers:
            messagebox.showerror("Ошибка", "Сначала добавьте клиента")
            return
        window = tk.Toplevel(self.root)
        window.title("Заказ")
        window.geometry("520x460")
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        customer_values = [f"{customer.id} - {customer.name}" for customer in customers]
        selected_customer = tk.StringVar()
        if order:
            selected_customer.set(next(value for value in customer_values if value.startswith(f"{order.customer_id} - ")))
        else:
            selected_customer.set(customer_values[0])
        order_date = tk.StringVar(value=order.order_date if order else date.today().isoformat())
        status = tk.StringVar(value=order.status if order else "новый")

        ttk.Label(frame, text="Клиент").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(frame, textvariable=selected_customer, values=customer_values, state="readonly").grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(frame, text="Дата").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=order_date).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(frame, text="Статус").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Combobox(frame, textvariable=status, values=STATUSES, state="readonly").grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(frame, text="Товары").grid(row=3, column=0, sticky="nw", pady=4)
        items_text = tk.Text(frame, height=10, width=48)
        items_text.grid(row=3, column=1, sticky="nsew", pady=4)
        items = order.items if order else []
        items_text.insert(
            "1.0",
            "\n".join(f"{item.product_name};{item.quantity};{item.price}" for item in items),
        )
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(3, weight=1)

        def save() -> None:
            try:
                customer_id = int(selected_customer.get().split(" - ", 1)[0])
                parsed_order = Order(
                    id=order.id if order else None,
                    customer_id=customer_id,
                    order_date=order_date.get().strip(),
                    status=status.get(),
                    items=parse_items_text(items_text.get("1.0", "end")),
                )
                if order:
                    self.db.update_order(parsed_order)
                    logger.info("order updated from gui: %s", parsed_order.id)
                else:
                    new_id = self.db.create_order(parsed_order)
                    logger.info("order created from gui: %s", new_id)
                window.destroy()
                self.load_orders()
            except ValueError as exc:
                messagebox.showerror("Ошибка", str(exc))

        ttk.Button(frame, text="Сохранить", command=save).grid(row=4, column=1, sticky="e", pady=12)

    def show_report(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Отчёт за месяц")
        window.geometry("560x420")
        text = tk.Text(window, wrap="word")
        text.pack(fill="both", expand=True, padx=10, pady=10)
        text.insert("1.0", json.dumps(self.db.report("month"), ensure_ascii=False, indent=2))
        text.configure(state="disabled")

    def open_customers_window(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Клиенты")
        window.geometry("760x440")
        columns = ("id", "name", "phone", "address")
        tree = ttk.Treeview(window, columns=columns, show="headings")
        for column, heading, width in (
            ("id", "ID", 70),
            ("name", "Имя", 220),
            ("phone", "Телефон", 160),
            ("address", "Адрес", 260),
        ):
            tree.heading(column, text=heading)
            tree.column(column, width=width, anchor="w")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        def load_customers() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for customer in self.db.list_customers():
                tree.insert("", "end", values=(customer.id, customer.name, customer.phone, customer.address))

        def selected_customer() -> Customer:
            selected = tree.selection()
            if not selected:
                raise ValueError("выберите клиента")
            customer = self.db.get_customer(int(tree.item(selected[0], "values")[0]))
            if customer is None:
                raise ValueError("клиент не найден")
            return customer

        buttons = ttk.Frame(window, padding=10)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Добавить", command=lambda: self.open_customer_form(window, load_customers)).pack(side="left")
        ttk.Button(buttons, text="Редактировать", command=lambda: self.edit_customer(selected_customer, window, load_customers)).pack(side="left", padx=8)
        ttk.Button(buttons, text="Удалить", command=lambda: self.delete_customer(selected_customer, load_customers)).pack(side="left")
        load_customers()

    def edit_customer(self, selected_customer, parent, reload_callback) -> None:
        try:
            customer = selected_customer()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        self.open_customer_form(parent, reload_callback, customer)

    def delete_customer(self, selected_customer, reload_callback) -> None:
        try:
            customer = selected_customer()
            if not messagebox.askyesno("Удаление", "Удалить выбранного клиента?"):
                return
            self.db.delete_customer(customer.id)
            reload_callback()
            self.load_orders()
        except ValueError as exc:
            messagebox.showerror("Ошибка", str(exc))

    def open_customer_form(self, parent, reload_callback, customer: Customer = None) -> None:
        window = tk.Toplevel(parent)
        window.title("Клиент")
        frame = ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        name = tk.StringVar(value=customer.name if customer else "")
        phone = tk.StringVar(value=customer.phone if customer else "")
        address = tk.StringVar(value=customer.address if customer else "")
        for row, label, variable in (
            (0, "Имя", name),
            (1, "Телефон", phone),
            (2, "Адрес", address),
        ):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
            ttk.Entry(frame, textvariable=variable, width=42).grid(row=row, column=1, sticky="ew", pady=4)
        frame.columnconfigure(1, weight=1)

        def save() -> None:
            try:
                saved_customer = Customer(
                    id=customer.id if customer else None,
                    name=name.get(),
                    phone=phone.get(),
                    address=address.get(),
                )
                if customer:
                    self.db.update_customer(saved_customer)
                else:
                    self.db.create_customer(saved_customer)
                window.destroy()
                reload_callback()
                self.load_orders()
            except ValueError as exc:
                messagebox.showerror("Ошибка", str(exc))

        ttk.Button(frame, text="Сохранить", command=save).grid(row=3, column=1, sticky="e", pady=12)


def parse_items_text(value: str):
    items = []
    for line in value.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split(";")]
        if len(parts) != 3:
            raise ValueError("формат товара: название;количество;цена")
        items.append(
            OrderItem(
                product_name=parts[0],
                quantity=int(parts[1]),
                price=float(parts[2].replace(",", ".")),
            )
        )
    return items


def main() -> None:
    root = tk.Tk()
    DeliveryApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
