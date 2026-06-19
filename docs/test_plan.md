# План тестирования

## Автоматические проверки

Команды:

```bash
python -m pytest
python -m pytest --cov=. --cov-report=term-missing --cov-fail-under=60
python -m compileall .
```

Проверяются:

- создание, чтение, обновление и удаление клиентов;
- запрет удаления клиента с заказами;
- создание, чтение, обновление и удаление заказов;
- фильтрация заказов по статусу и дате;
- расчёт суммы заказа;
- отчёт по статусам;
- топ клиентов по сумме заказов;
- выручка за период;
- импорт и экспорт JSON;
- импорт и экспорт XML;
- отклонение некорректных импортируемых данных.

## Ручные проверки CLI

```bash
python delivery.py customers add --name "Иван" --phone "+79990000000" --address "Москва"
python delivery.py orders add --customer-id 1 --date 2025-04-20 --status новый --item "Пицца:2:750"
python delivery.py orders list --status новый
python delivery.py report --period month
python delivery.py export --file orders_backup.json
python delivery.py export --file orders_backup.xml
python delivery.py import --file orders_backup.json
python delivery.py import --file orders_backup.xml
```

## Ручные проверки GUI

```bash
python main_gui.py
```

Проверяются:

- открытие главного окна;
- отображение списка заказов;
- фильтр по статусу;
- добавление заказа через форму;
- редактирование заказа через форму;
- удаление заказа;
- окно клиентов;
- кнопка `Показать отчёт`.

