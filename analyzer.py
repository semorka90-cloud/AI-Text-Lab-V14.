"""Підготовка промптів, статистичний аналіз та побудова графіків."""
import re
import time
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ai_client import APIClientError


TASKS = {
    'summary': 'Стисни наведений текст до 2–3 точних речень. Не вигадуй фактів.',
    'keywords': 'Виділи 5 ключових слів/словосполучень з наведеного тексту. Подай нумерований список.',
    'ideas': 'Сформулюй 3 практичні ідеї, що логічно випливають з тексту. Подай нумерований список.',
}


class TextAnalyzer:
    """Керує поетапним опрацюванням записів із захистом від збоїв API."""

    def __init__(self, client, task: str, max_chars: int):
        if task not in TASKS:
            raise ValueError('Невідомий тип задачі.')
        self._client, self._task, self._max_chars = client, task, max_chars

    def build_prompt(self, text: str) -> str:
        return f'ЗАВДАННЯ: {TASKS[self._task]}\n\nТЕКСТ:\n{text[:self._max_chars]}'

    def run(self, records: list[dict], notify=print) -> list[dict]:
        results = []
        for n, row in enumerate(records, start=1):
            notify(f'[{n}/{len(records)}] Оброблення: {row["title"]}')
            start = time.perf_counter()
            try:
                reply = self._client.request(self.build_prompt(row['text']))
                status, error = 'OK', ''
            except APIClientError as exc:
                reply, status, error = '', 'ERROR', str(exc)
                notify(f'  ! Помилка API: {error}')
            elapsed = round(time.perf_counter() - start, 3)
            source_words = len(re.findall(r'\S+', row['text']))
            reply_words = len(re.findall(r'\S+', reply))
            results.append({
                'id': row['id'], 'title': row['title'], 'source_text': row['text'],
                'task': self._task, 'answer': reply, 'status': status, 'error': error,
                'source_words': source_words, 'answer_words': reply_words,
                'compression_pct': round(100 * (1 - reply_words / source_words), 1) if source_words and reply else None,
                'seconds': elapsed,
            })
            notify(f'  -> {status}, {elapsed:.3f} с; слів: {source_words} → {reply_words}')
        return results


def create_charts(results: list[dict], output_dir: Path) -> tuple[Path, Path]:
    """Створює стовпчикову діаграму обсягів та лінійний графік часу."""
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(results)
    x = list(range(len(frame)))
    labels = [str(s)[:15] for s in frame['title']]
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9})
    fig, ax = plt.subplots(figsize=(9, 4.1))
    ax.bar([i - 0.19 for i in x], frame['source_words'].astype(float), width=0.38, label='Вхідний текст')
    ax.bar([i + 0.19 for i in x], frame['answer_words'].astype(float), width=0.38, label='Відповідь API')
    ax.set_xticks(x, labels)
    ax.set_ylabel('Кількість слів')
    ax.set_title('Порівняння обсягів тексту до та після аналізу')
    ax.grid(axis='y', alpha=0.25)
    ax.legend()
    fig.tight_layout()
    words_path = folder / 'chart_words.png'
    fig.savefig(words_path, dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 3.7))
    ax.plot(x, frame['seconds'].astype(float), marker='o', linewidth=2, label='Час оброблення запису')
    ax.set_xticks(x, labels)
    ax.set_ylabel('Секунди')
    ax.set_title('Тривалість оброблення окремих записів')
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    times_path = folder / 'chart_time.png'
    fig.savefig(times_path, dpi=160)
    plt.close(fig)
    return words_path, times_path
