# ЛР 3. Размещение датчиков на графе

**Одинцов Илья · Б24-517 · Вариант 9 · Трек A**

## Установка и запуск

Результаты рассчитаны с Python 3.13.12. В терминале из папки этой работы:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --out repro
```

В Windows команды установки и запуска:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py --out repro
```

Запуск без параметров записывает полную серию в `results/`. Для повторения одного запуска:

```bash
.venv/bin/python run.py --seed 10115 --out repro_single
```

Основные параметры и все 20 seed приведены в `config.json`. Другую конфигурацию этой постановки можно передать через `--config path/to/config.json`. Значения целевых функций, векторы и траектории воспроизводятся при тех же данных и параметрах. Время выполнения зависит от компьютера.

## Состав

- [Отчёт](LR03_report.pdf) с моделью, блок-схемой, фронтом Парето и тремя сценариями.
- `data/instance.json` содержит связный граф из 24 вершин и 16 площадок с ценами и радиусами. Seed генерации 10315.
- `algorithm.py` реализует NSGA-II, ГА со взвешенной суммой, целевые функции и отдельный точный ориентир.
- `run.py` выполняет по 20 независимых запусков двух методов с бюджетом 4 800 оценок на запуск. У взвешенного ГА бюджет делится между 15 наборами весов.
- `results/runs.csv` и `results/summary.csv` дают показатели каждого запуска и их статистику.
- `results/front_nsga2.csv` и `results/front_weighted.csv` содержат объединённые фронты соответствующих методов. `results/front_exact.csv` содержит фронт полного перебора. В `results/per_run_fronts.csv` есть отдельные фронты по seed, а в `results/weighted_winners.csv` — победители по каждому набору весов. `results/pareto.png` показывает три проекции для первого seed.
- `results/representative_solutions.json` и `results/placements.png` описывают три размещения. В JSON перечислены последствия отказа каждого установленного датчика. `results/reference.json` содержит параметры точного ориентира и гиперобъёма.

Числовая маска кодирует площадки по порядку списка `sites` с младшего бита. `sensor_nodes` перечисляет номера вершин графа. Чтобы повторно сгенерировать исходный файл отдельно:

```bash
.venv/bin/python generate_data.py --out regenerated/instance.json
```
