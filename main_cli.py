import argparse
import json
import sys
from datetime import date

from data_export import export_orders, import_orders
from database import Database
from logger_config import setup_logging
from models import Customer, Order, OrderItem, STATUSES


logger = setup_logging()


def write_output(value) -> None:
    sys.stdout.write(f"{value}\n")


def parse_item(value: str) -> OrderItem:
    parts = [part.strip() for part in value.split(":")]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("item format must be product:quantity:price")
    try:
        return OrderItem(product_name=parts[0], quantity=int(parts[1]), price=float(parts[2]))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def dump_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def handle_report(args, db: Database) -> None:
    write_output(dump_json(db.report(args.period)))
    logger.info("report generated for period %s", args.period)


def handle_export(args, db: Database) -> None:
    path = export_orders(db, args.file)
    write_output(f"Экспортировано: {path}")
    logger.info("orders exported to %s", path)


def handle_import(args, db: Database) -> None:
    result = import_orders(db, args.file)
    write_output(dump_json(result))
    logger.info("orders imported from %s", args.file)


def handle_customer_list(args, db: Database) -> None:
    write_output(dump_json([customer.to_dict() for customer in db.list_customers()]))


def handle_customer_add(args, db: Database) -> None:
    customer_id = db.create_customer(Customer(name=args.name, phone=args.phone, address=args.address))
    write_output(f"Клиент создан: {customer_id}")
    logger.info("customer created: %s", customer_id)


def handle_customer_update(args, db: Database) -> None:
    existing = db.get_customer(args.id)
    if existing is None:
        raise ValueError("customer not found")
    customer = Customer(
        id=args.id,
        name=args.name if args.name is not None else existing.name,
        phone=args.phone if args.phone is not None else existing.phone,
        address=args.address if args.address is not None else existing.address,
    )
    db.update_customer(customer)
    write_output("Клиент обновлён")
    logger.info("customer updated: %s", args.id)


def handle_customer_delete(args, db: Database) -> None:
    if not db.delete_customer(args.id):
        raise ValueError("customer not found")
    write_output("Клиент удалён")
    logger.info("customer deleted: %s", args.id)


def handle_order_list(args, db: Database) -> None:
    orders = db.list_orders_detailed(
        status=args.status,
        date_from=args.date_from,
        date_to=args.date_to,
    )
    write_output(dump_json(orders))


def handle_order_add(args, db: Database) -> None:
    order = Order(
        customer_id=args.customer_id,
        order_date=args.date,
        status=args.status,
        items=args.item,
    )
    order_id = db.create_order(order)
    write_output(f"Заказ создан: {order_id}")
    logger.info("order created: %s", order_id)


def handle_order_update(args, db: Database) -> None:
    existing = db.get_order(args.id)
    if existing is None:
        raise ValueError("order not found")
    order = Order(
        id=args.id,
        customer_id=args.customer_id if args.customer_id is not None else existing.customer_id,
        order_date=args.date if args.date is not None else existing.order_date,
        status=args.status if args.status is not None else existing.status,
        items=args.item if args.item else existing.items,
    )
    db.update_order(order)
    write_output("Заказ обновлён")
    logger.info("order updated: %s", args.id)


def handle_order_delete(args, db: Database) -> None:
    if not db.delete_order(args.id):
        raise ValueError("order not found")
    write_output("Заказ удалён")
    logger.info("order deleted: %s", args.id)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Система учёта заказов доставки")
    parser.add_argument("--db", default=None, help="путь к SQLite-файлу")
    subparsers = parser.add_subparsers(dest="command", required=True)

    report_parser = subparsers.add_parser("report")
    report_parser.add_argument("--period", choices=("day", "week", "month"), default="month")
    report_parser.set_defaults(handler=handle_report)

    export_parser = subparsers.add_parser("export")
    export_parser.add_argument("--file", required=True)
    export_parser.set_defaults(handler=handle_export)

    import_parser = subparsers.add_parser("import")
    import_parser.add_argument("--file", required=True)
    import_parser.set_defaults(handler=handle_import)

    customers_parser = subparsers.add_parser("customers")
    customer_subparsers = customers_parser.add_subparsers(dest="action", required=True)
    customer_list_parser = customer_subparsers.add_parser("list")
    customer_list_parser.set_defaults(handler=handle_customer_list)
    customer_add_parser = customer_subparsers.add_parser("add")
    customer_add_parser.add_argument("--name", required=True)
    customer_add_parser.add_argument("--phone", default="")
    customer_add_parser.add_argument("--address", default="")
    customer_add_parser.set_defaults(handler=handle_customer_add)
    customer_update_parser = customer_subparsers.add_parser("update")
    customer_update_parser.add_argument("id", type=int)
    customer_update_parser.add_argument("--name")
    customer_update_parser.add_argument("--phone")
    customer_update_parser.add_argument("--address")
    customer_update_parser.set_defaults(handler=handle_customer_update)
    customer_delete_parser = customer_subparsers.add_parser("delete")
    customer_delete_parser.add_argument("id", type=int)
    customer_delete_parser.set_defaults(handler=handle_customer_delete)

    orders_parser = subparsers.add_parser("orders")
    order_subparsers = orders_parser.add_subparsers(dest="action", required=True)
    order_list_parser = order_subparsers.add_parser("list")
    order_list_parser.add_argument("--status", choices=STATUSES)
    order_list_parser.add_argument("--date-from")
    order_list_parser.add_argument("--date-to")
    order_list_parser.set_defaults(handler=handle_order_list)
    order_add_parser = order_subparsers.add_parser("add")
    order_add_parser.add_argument("--customer-id", type=int, required=True)
    order_add_parser.add_argument("--date", default=date.today().isoformat())
    order_add_parser.add_argument("--status", choices=STATUSES, default="новый")
    order_add_parser.add_argument("--item", action="append", type=parse_item, required=True)
    order_add_parser.set_defaults(handler=handle_order_add)
    order_update_parser = order_subparsers.add_parser("update")
    order_update_parser.add_argument("id", type=int)
    order_update_parser.add_argument("--customer-id", type=int)
    order_update_parser.add_argument("--date")
    order_update_parser.add_argument("--status", choices=STATUSES)
    order_update_parser.add_argument("--item", action="append", type=parse_item)
    order_update_parser.set_defaults(handler=handle_order_update)
    order_delete_parser = order_subparsers.add_parser("delete")
    order_delete_parser.add_argument("id", type=int)
    order_delete_parser.set_defaults(handler=handle_order_delete)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db = Database(args.db)
    try:
        args.handler(args, db)
    except ValueError as exc:
        logger.error("command failed: %s", exc)
        sys.stderr.write(f"Ошибка: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
