"""Імпорт та очищення CSV/JSON; експорт структурованих результатів."""
from pathlib import Path
import json
import re
import pandas as pd


class DatasetError(Exception):
    """Помилка читання чи перевірки даних."""


class TextDataset:
    def __init__(self, path: Path):
        self._path = Path(path)
        self.dropped = 0

    def load(self) -> list[dict]:
        if not self._path.is_file():
            raise DatasetError(f'Вхідного файлу не знайдено: {self._path}')
        try:
            if self._path.suffix.lower() == '.csv':
                frame = pd.read_csv(self._path, encoding='utf-8-sig', dtype=str, keep_default_na=False)
                rows = frame.to_dict(orient='records')
            elif self._path.suffix.lower() == '.json':
                rows = json.loads(self._path.read_text(encoding='utf-8-sig'))
            else:
                raise DatasetError('Формат не підтримується: потрібен CSV або JSON.')
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError, json.JSONDecodeError, OSError) as exc:
            raise DatasetError(f'Не вдалося прочитати дані: {exc}') from exc
        if not isinstance(rows, list):
            raise DatasetError('Вхідний JSON має містити масив об’єктів.')
        if not rows:
            raise DatasetError('Вхідний файл порожній.')
        cleaned, seen = [], set()
        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                self.dropped += 1
                continue
            text = re.sub(r'\s+', ' ', str(row.get('text', ''))).strip()
            if not text or text.lower() in {'nan', 'none'}:
                self.dropped += 1
                continue
            item_id = str(row.get('id', index)).strip() or str(index)
            if item_id in seen:
                item_id = f'{item_id}_{index}'
            seen.add(item_id)
            title = re.sub(r'\s+', ' ', str(row.get('title', 'Без назви'))).strip()
            cleaned.append({'id': item_id, 'title': title or 'Без назви', 'text': text})
        if not cleaned:
            raise DatasetError('Немає жодного запису з непорожнім полем text.')
        return cleaned


class ResultRepository:
    def __init__(self, output_dir: Path):
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    @property
    def path(self) -> Path:
        return self._output_dir

    def save(self, results: list[dict]) -> tuple[Path, Path]:
        csv_path = self._output_dir / 'analysis_results.csv'
        json_path = self._output_dir / 'analysis_results.json'
        frame = pd.DataFrame(results)
        frame.to_csv(csv_path, index=False, encoding='utf-8-sig')
        json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        return csv_path, json_path
