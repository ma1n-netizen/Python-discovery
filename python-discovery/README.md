# Python Discovery

Сборщик новых Python-пакетов и интересных материалов из PyPI, Hacker News и
GitHub Marketplace. Каждая запись, исходные поля источника и результат анализа
сохраняются в JSON. Пакеты не устанавливаются и найденный код не запускается.

## Быстрый запуск

Требуется Python 3.11+ и установленный Ollama.

```powershell
cd python-discovery
python -m pip install -e .
ollama pull qwen2.5:0.5b
python -m python_discovery
```

Для запуска Ollama отдельно используйте `ollama serve`. Отчёт по умолчанию
создаётся в `data/latest.json`. Каждый finding содержит нормализованные поля,
полученные поля источника в `raw` и анализ Ollama в `analysis`.

Можно задать модель, URL Ollama, лимит записей и файл отчёта:

```powershell
python -m python_discovery --model qwen2.5:0.5b --limit 20 --output data/latest.json
python -m python_discovery --skip-analysis --output data/latest.json
```

Переменные окружения: `OLLAMA_MODEL`, `OLLAMA_HOST`. Сбой источника или Ollama
отражается в JSON отчёте; при сбое анализа процесс завершается с кодом 1.

## Источники

- **PyPI** — официальный RSS новых проектов `pypi.org/rss/packages.xml`.
- **Hacker News** — публичный Algolia Search API, недавние stories по запросу
  `python`.
- **GitHub Marketplace** — публичный поиск Actions и Apps по `python`.
  Результаты поиска нормализуются из ответа GitHub; поддержан HTML fallback.
  У Marketplace REST API нет публичного поискового endpoint для всех listings.
  Если формат страницы поиска изменится, ошибка источника попадёт в JSON.

Каждый источник запрашивается независимо, поэтому недоступность одного не
мешает собрать остальные. В отчёт сохраняются ошибки, счётчик записей и
исходные данные. Тексты и описания из интернета считаются недоверенными
входными данными модели; найденные пакеты не устанавливаются и не исполняются.

## GitHub Actions

Workflow `.github/workflows/python-discovery.yml` запускается по расписанию
раз в шесть часов (UTC) и вручную через `workflow_dispatch`. На GitHub-hosted
Ubuntu runner он устанавливает Ollama, загружает `qwen2.5:0.5b`, собирает и
анализирует результаты, сохраняет `data/latest.json`, загружает отчёт как
artifact и обновляет JSON в репозитории. Модель кешируется между запусками,
если GitHub Actions cache доступен.

Используется компактная квантованная модель `qwen2.5:0.5b` размером около
400 МБ; первый запуск может быть дольше обычного из-за загрузки модели.
Репозиторию нужно разрешить GitHub Actions создавать содержимое репозитория
(workflow использует `contents: write` для сохранения актуального JSON).
Расписание GitHub Actions задаётся в UTC и может запускаться с задержкой.

## Тесты

Используются только стандартные `unittest`:

```powershell
python -m unittest discover -s tests -v
```
