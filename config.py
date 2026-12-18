"""Налаштування практичної роботи 10–12, варіант 14."""
from dataclasses import dataclass
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent


@dataclass
class AppConfig:
    model: str = 'gemma3:1b'
    api_url: str = 'http://127.0.0.1:11434/api/chat'
    timeout: int = 120
    temperature: float = 0.3
    max_items: int = 10
    max_chars: int = 2500
    input_file: str = 'data/sample_texts.csv'
    output_dir: str = 'results'
    task: str = 'summary'

    @classmethod
    def load(cls, path: Path):
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
        except FileNotFoundError as exc:
            raise ValueError(f'Файл налаштувань не знайдено: {path}') from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f'Помилка JSON у налаштуваннях: {exc}') from exc
        if not isinstance(raw, dict):
            raise ValueError('Корінь config.json має бути об’єктом JSON.')
        extra = set(raw) - set(cls.__dataclass_fields__)
        if extra:
            raise ValueError('Невідомі параметри: ' + ', '.join(sorted(extra)))
        try:
            cfg = cls(**raw)
            cfg.validate()
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Некоректні налаштування: {exc}') from exc
        return cfg

    def validate(self):
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError('model не може бути порожнім.')
        if not isinstance(self.api_url, str) or not self.api_url.startswith(('http://', 'https://')):
            raise ValueError('api_url має починатися з http:// або https://.')
        if not isinstance(self.timeout, (float, int)) or not 1 <= self.timeout <= 600:
            raise ValueError('timeout має бути від 1 до 600 секунд.')
        if not isinstance(self.temperature, (int, float)) or not 0 <= self.temperature <= 2:
            raise ValueError('temperature має бути від 0 до 2.')
        if not isinstance(self.max_items, int) or not 1 <= self.max_items <= 1000:
            raise ValueError('max_items має бути від 1 до 1000.')
        if not isinstance(self.max_chars, int) or not 50 <= self.max_chars <= 50000:
            raise ValueError('max_chars має бути від 50 до 50000.')
        if self.task not in {'summary', 'keywords', 'ideas'}:
            raise ValueError('task: summary, keywords або ideas.')
