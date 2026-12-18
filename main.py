"""Практичні роботи 10–12, варіант 14. Аналіз текстів через Ollama API."""
import argparse
import sys
from pathlib import Path
from contextlib import nullcontext
from config import AppConfig, BASE_DIR
from data_manager import DatasetError, TextDataset, ResultRepository
from ai_client import AIClient
from analyzer import TextAnalyzer, create_charts, TASKS
from html_report import HTMLReport
from demo_api import DemoAPIServer


def get_arguments():
    parser = argparse.ArgumentParser(description='AI Text Lab: оброблення текстів за допомогою API')
    parser.add_argument('--mode', choices=['ollama', 'demo'], help='Тип API: реальний Ollama чи локальний тестовий')
    parser.add_argument('--input', help='Шлях до CSV або JSON файлу')
    parser.add_argument('--task', choices=list(TASKS), help='summary / keywords / ideas')
    parser.add_argument('--max-items', type=int, help='Кількість текстів для аналізу')
    parser.add_argument('--temperature', type=float, help='Параметр моделі від 0 до 2')
    parser.add_argument('--timeout', type=int, help='Час очікування відповіді, секунди')
    parser.add_argument('--output', help='Папка результатів')
    parser.add_argument('--no-menu', action='store_true', help='Вимкнути запитання та взяти параметри з config.json')
    return parser.parse_args()


def choose_interactive(cfg):
    print('\nОберіть режим: [1] Ollama (справжня модель), [2] Demo (тестовий API)')
    mode = input('Режим [1]: ').strip()
    if mode not in ('', '1', '2'):
        raise ValueError('Режим: тільки 1 або 2.')
    selected = 'demo' if mode == '2' else 'ollama'
    print('Тип аналізу: [1] Короткий виклад, [2] Ключові слова, [3] Ідеї')
    task_value = input('Дія [1]: ').strip()
    if task_value not in ('', '1', '2', '3'):
        raise ValueError('Дія: тільки 1, 2 або 3.')
    task = {'': 'summary', '1': 'summary', '2': 'keywords', '3': 'ideas'}[task_value]
    size = input(f'Кількість текстів [до {cfg.max_items}]: ').strip()
    if size:
        try:
            count = int(size)
        except ValueError as exc:
            raise ValueError('Кількість текстів має бути цілим числом.') from exc
        if not 1 <= count <= cfg.max_items:
            raise ValueError(f'Кількість має бути від 1 до {cfg.max_items}.')
        cfg.max_items = count
    return selected, task


def execute(args):
    cfg = AppConfig.load(BASE_DIR / 'config.json')
    if args.input is not None:
        cfg.input_file = args.input
    if args.output is not None:
        cfg.output_dir = args.output
    if args.max_items is not None:
        cfg.max_items = args.max_items
    if args.temperature is not None:
        cfg.temperature = args.temperature
    if args.timeout is not None:
        cfg.timeout = args.timeout
    if args.task is not None:
        cfg.task = args.task
    cfg.validate()
    mode = args.mode or 'ollama'
    if sys.stdin.isatty() and not args.no_menu and args.mode is None and args.task is None:
        mode, cfg.task = choose_interactive(cfg)
    infile = Path(cfg.input_file)
    if not infile.is_absolute():
        infile = BASE_DIR / infile
    out = Path(cfg.output_dir)
    if not out.is_absolute():
        out = BASE_DIR / out
    print('=' * 68)
    print('ПРАКТИЧНІ РОБОТИ 10–12 | ВАРІАНТ 14 | AI TEXT LAB')
    print('=' * 68)
    print(f'Режим: {"тестовий HTTP-сервер" if mode == "demo" else "РЕАЛЬНИЙ API Ollama"}')
    print(f'Файл: {infile.name}; завдання: {cfg.task}')
    if mode == 'ollama':
        print(f'Модель: {cfg.model}')
    dataset = TextDataset(infile)
    records = dataset.load()[:cfg.max_items]
    print(f'Завантажено записів: {len(records)}. Пропущено: {dataset.dropped}')
    repository = ResultRepository(out)
    service = DemoAPIServer() if mode == 'demo' else nullcontext()
    with service as mock:
        endpoint = mock.url if mode == 'demo' else cfg.api_url
        client = AIClient(endpoint, cfg.model, cfg.timeout, cfg.temperature)
        results = TextAnalyzer(client, cfg.task, cfg.max_chars).run(records)
    csv_path, json_path = repository.save(results)
    charts = create_charts(results, out)
    html_path = HTMLReport(out).create(results, mode, cfg.model, dataset.dropped)
    print('\n' + '-' * 68)
    print(f'Результати: {sum(x["status"] == "OK" for x in results)}/{len(results)} успішно')
    for dest in [csv_path, json_path, *charts, html_path]:
        print(f'Збережено: {dest}')
    print('Зведену таблицю та графіки збережено в report.html.')
    return 0 if all(x['status'] == 'OK' for x in results) else 2


if __name__ == '__main__':
    try:
        sys.exit(execute(get_arguments()))
    except (ValueError, DatasetError, OSError) as exc:
        print(f'ПОМИЛКА: {exc}', file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('\nОброблення перервано користувачем.', file=sys.stderr)
        sys.exit(130)
