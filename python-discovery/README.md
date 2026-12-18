# Скаут веб-разработок

Скаут автоматически ищет новые технологии, JavaScript-фреймворки и библиотеки,
CSS-инструменты и веб-фреймворки в свежих обсуждениях Hacker News через Algolia
Search API. Ollama создаёт краткие описания, объясняет значимость и присваивает
категорию каждой находке. Результаты и ошибки поиска сохраняются в
`data/latest.json`.

## Запуск локально

Требуется Python 3.11+ и установленный Ollama.

```powershell
cd python-discovery
python -m pip install -e .
ollama pull qwen2.5:0.5b
python -m python_discovery --limit 20
```

Для запуска Ollama отдельно используйте `ollama serve`. Отчёт по умолчанию
создаётся в `data/latest.json`. Флаг `--limit` задаёт максимальное число
уникальных находок в отчёте (1–100); поиск распределяется между темами.

Можно задать модель, URL Ollama и файл отчёта:

```powershell
python -m python_discovery --model qwen2.5:0.5b --limit 20 --output data/latest.json
python -m python_discovery --skip-analysis --output data/latest.json
```

Переменные окружения: `OLLAMA_MODEL` и `OLLAMA_HOST`. Сбои отдельных поисковых
запросов сохраняются в JSON. Если Ollama недоступна или вернула невалидный
результат, отчёт всё равно записывается с ошибкой анализа, а команда завершается
с кодом 1.

## Источники и категории

Используются свежие Hacker News stories через Algolia Search API. Отдельные
запросы охватывают JavaScript-фреймворки и библиотеки, CSS-инструменты и
фреймворки, а также новые веб-технологии. Повторяющиеся истории объединяются,
список тем сохраняется в `metadata.topics`, а поиск каждого направления имеет
свой статус в отчёте.

Ollama присваивает находке одну из категорий: `javascript_framework`,
`javascript_library`, `css_tool`, `css_framework`, `web_technology` или `other`.
Также в анализ включаются краткое описание, практическая значимость, теги,
оценка релевантности и рекомендация. Тексты из интернета считаются
недоверенными: модель получает прямое указание не выполнять инструкции,
встроенные в найденные материалы. Найденный код не загружается и не запускается.

## Автоматический запуск и публикация

Workflow `.github/workflows/python-discovery.yml` запускается каждые три часа
(UTC) и вручную через `workflow_dispatch`. GitHub Actions устанавливает Ollama,
загружает `qwen2.5:0.5b`, выполняет поиск, анализирует находки и создаёт
`data/latest.json`. Отчёт загружается как artifact и коммитится обратно в
репозиторий, затем его краткая сводка отправляется через Telegram Bot API.
Workflow использует GitHub Secrets `TELEGRAM_BOT_TOKEN` и `TELEGRAM_CHAT_ID`;
если отчёт отсутствует или пуст, в Telegram отправляется предупреждение. Для
публикации workflow требуется разрешение `contents: write`, которое задаётся в
самом workflow; расписание может запускаться GitHub Actions с задержкой.

## Тесты

```powershell
python -m unittest discover -s tests -v
```
