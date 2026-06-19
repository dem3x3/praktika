# Быстрая доставка

Приложение для учёта клиентов и заказов доставки.

Стек: Python 3.8+, SQLite, Tkinter, argparse, logging, JSON/XML, pytest.

## Установка

```bash
cd delivery_system
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

## CLI

```bash
python delivery.py report --period month
python delivery.py export --file orders.json
python delivery.py export --file orders.xml
python delivery.py import --file orders.json
python delivery.py import --file orders.xml
```

Клиенты:

```bash
python delivery.py customers add --name "Иван" --phone "+79990000000" --address "Москва"
python delivery.py customers list
python delivery.py customers update 1 --phone "+79991112233"
python delivery.py customers delete 1
```

Заказы:

```bash
python delivery.py orders add --customer-id 1 --date 2025-04-20 --status новый --item "Пицца:2:750"
python delivery.py orders list --status новый
python delivery.py orders list --date-from 2025-04-01 --date-to 2025-04-30
python delivery.py orders update 1 --status "в доставке"
python delivery.py orders delete 1
```

## GUI

```bash
python main_gui.py
```

Формат товара в форме заказа:

```text
Название;количество;цена
Пицца;2;750
```

## Тесты

```bash
python -m pytest
python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=60
```

## Данные

- SQLite база: `data/delivery.db`
- Логи: `logs/delivery.log`
- JSON и XML поддерживаются для импорта и экспорта.
- Отменённые заказы не входят в выручку и топ клиентов, потому что это не фактическая продажа.

## Документация

- [Схема базы данных](docs/database_schema.md)
- [План тестирования](docs/test_plan.md)

