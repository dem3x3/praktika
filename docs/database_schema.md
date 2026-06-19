# Схема базы данных

Проект использует SQLite. Файл базы создаётся автоматически в `data/delivery.db`.

## Таблица `customers`

| Поле | Тип | Ограничения |
| --- | --- | --- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT |
| `name` | TEXT | NOT NULL |
| `phone` | TEXT | |
| `address` | TEXT | |

## Таблица `orders`

| Поле | Тип | Ограничения |
| --- | --- | --- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT |
| `customer_id` | INTEGER | NOT NULL, FOREIGN KEY `customers(id)` |
| `order_date` | TEXT | NOT NULL, ISO-дата `YYYY-MM-DD` |
| `status` | TEXT | NOT NULL, только `новый`, `в доставке`, `выполнен`, `отменён` |
| `total` | REAL | NOT NULL |

Связь с клиентом настроена как `ON DELETE RESTRICT`, поэтому клиента нельзя удалить, пока у него есть заказы.

## Таблица `order_items`

| Поле | Тип | Ограничения |
| --- | --- | --- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT |
| `order_id` | INTEGER | NOT NULL, FOREIGN KEY `orders(id)` |
| `product_name` | TEXT | NOT NULL |
| `quantity` | INTEGER | NOT NULL, больше 0 |
| `price` | REAL | NOT NULL, не меньше 0 |

Связь с заказом настроена как `ON DELETE CASCADE`, поэтому товары удаляются вместе с заказом.

## SQL-логика

- CRUD клиентов реализован через `INSERT`, `SELECT`, `UPDATE`, `DELETE`.
- Перед удалением клиента выполняется проверка наличия заказов.
- Итоговая сумма заказа пересчитывается по товарам в модели `Order`.
- Фильтрация заказов выполняется по статусу, начальной дате и конечной дате.
- Отчёт использует агрегаты `COUNT(*)` и `SUM(total)`.
- Отменённые заказы не включаются в выручку и топ клиентов, потому что они не являются фактически выполненной продажей.

