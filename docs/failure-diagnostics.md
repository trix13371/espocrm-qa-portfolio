# Диагностика падений и проверка CI-вложений

Текущий дефект инфраструктуры: [Issue #2](https://github.com/trix13371/espocrm-qa-portfolio/issues/2). Playwright сохранял trace/screenshot в test-results, но workflow не загружал эту папку с временного runner. В новой версии после любого исхода тестов выполняется экспорт допустимых диагностических данных; upload-artifact также имеет if: always(). Ошибка продуктового шага продолжает делать CI неуспешным.

## Что публикуется

- JUnit и self-contained HTML для основного Chromium-прогона.
- Отдельные JUnit/HTML для пяти smoke-проверок Firefox; они пересекаются с Chromium и не считаются новыми уникальными кейсами.
- PNG и **сокращённый trace действий/скриншотов**. Экспорт исключает сетевые события, HTTP-заголовки, тела запросов/ответов, DOM-снимки, исходники, введённые значения и результаты вызовов. У trace остаются действия, селекторы, временная шкала и кадры. DOM/network-вкладки такого trace не предназначены для анализа.
- Отдельные разрешённые CDP-JSON/PNG согласно существующему диагностическому кейсу.

Сырой trace остаётся в локальном игнорируемом test-results. Он может содержать тестовые пароли и session data; в публичный artifact не попадает. Все страницы и кадры этого стенда содержат только синтетические данные.

## Как доказана работа capture

```bash
python scripts/verify_failure_capture.py
```

Отдельная offline-страница намеренно не совпадает с ожидаемым заголовком. Скрипт требует pytest exit code **1**, ровно один failure без ошибок/skip, новый валидный trace ZIP и PNG. После этого выполняется тот же экспорт сокращённого trace. Каждый запуск получает новую папку: старые файлы не могут дать ложный успех.

В CI этот результат имеет отдельный artifact offline-failure-capture-proof. Его JUnit содержит ожидаемое падение и не смешивается с продуктовой регрессией. Exit 0 самого проверяющего скрипта означает «capture подтверждён», а не «продуктовый тест прошёл».

Два малых теста экспорта используют секрет-маркер в network, DOM, source, введённом значении, result/error и storage state. Маркер должен отсутствовать в экспортируемом ZIP. Сначала проверка падала на простом копировании ZIP; после allowlist-экспорта прошла. Покрыты имена поля кадра file (trace v10) и sha1 (предыдущий формат).

Локально 8 декабря 2026: полный основной набор - **39 passed in 51.12s** (16 UI, 21 API, 2 проверки экспорта); smoke Firefox - **5 passed in 21.34s**. Offline capture выполнен отдельно и не прибавляется к passed продуктового набора. Актуальные результаты каждого CI сохраняются в JUnit/HTML.

```bash
python -m playwright install chromium firefox
python -m pytest -q --browser chromium --junitxml=reports/ui-junit.xml --html=reports/ui-report.html --self-contained-html
python -m pytest -q -m smoke --browser firefox --output=test-results-firefox --junitxml=reports/firefox-junit.xml
```

Источники: [Playwright pytest artifacts](https://playwright.dev/python/docs/test-runners), [pytest-html](https://pytest-html.readthedocs.io/en/latest/user_guide.html).
