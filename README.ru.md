# money-lanes

Визуализатор денежных потоков (Sankey по датам и группам счетов) и стартовый каркас симулятора для личного финансового планирования.

- **Каждая валюта считается отдельно:** курсы в `sizing.rates` влияют только на ширину лент, но никогда на суммы и итоги.
- **Один автономный HTML:** `flows.json` собирается в готовый файл без внешних шрифтов, CDN и бэкенда.
- **Интерактивный UI:** светлая и тёмная темы, переключение сценариев, вкладки периодов, перетаскивание групп счетов, подсветка дорожек, тултипы.
- **Стартер-кит:** упрощённый дневной симулятор (`moneylanes.sim`), импорт из CSV и экспериментальный импорт из `hledger`, а также шаблоны для работы с ИИ-агентом (`AGENTS.md`, `templates/`).
- **Без рантайм-зависимостей:** только стандартная библиотека Python ≥ 3.12.

Английская документация: [README.md](README.md).

## Быстрый старт

```bash
uv run moneylanes demo -o out/demo.html
```

Откройте `out/demo.html` в любом браузере.

Пересобрать демо из Python-симулятора:

```bash
uv run python examples/demo/build_demo.py
```

## Команды CLI

```bash
# Собрать flows.json в автономный HTML
uv run moneylanes build path/to/flows.json -o out/report.html

# Импортировать CSV переводов в flows.json
uv run moneylanes import-csv examples/demo/transfers.csv -o out/csv_flows.json --base EUR --rate USD=0.92

# Импортировать `hledger print -O csv` (только транзакции из 2 проводок; экспериментально)
uv run moneylanes import-hledger forecast.csv -o out/hl_flows.json --base EUR --rate USD=0.92
```

## Документация

- [`docs/format.md`](docs/format.md) — спецификация формата `flows.json`.
- [`docs/starter-kit.md`](docs/starter-kit.md) — как адаптировать проект под свои счета (вручную или с ИИ-агентом).
- [`AGENTS.md`](AGENTS.md) — правила для ИИ-агента.
- [`templates/`](templates/) — пустые шаблоны `context.md` и `decisions.md`.

## Приватность

Храните все личные данные, модели и выгрузки в папке `private/` — она добавлена в `.gitignore`. Не коммитьте реальные остатки и условия своих счетов.

## Разработка

```bash
uv run pytest -q
uvx ruff check .
uvx ruff format --check .
```

## Ограничения

- `moneylanes.sim` — упрощённая дневная модель (капитализация 1-го числа, без комиссий, налогов и сложных правил банков). Под свои условия дописывайте логику в `private/`.
- Импорт из `hledger` поддерживает только транзакции с 2 проводками (экспериментальная функция).
- Вместо JS-слайдеров используются сценарии: сгенерируйте несколько вариантов в `flows.json` и переключайте их в шапке отчёта.

## Лицензия

MIT — см. [LICENSE](LICENSE).
