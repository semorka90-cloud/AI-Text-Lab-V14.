"""HTTP-клієнт для Ollama API (/api/chat)."""
import requests


class APIClientError(Exception):
    """Очікувана помилка взаємодії з моделлю або сервером."""


class AIClient:
    """Інкапсулює формування HTTP-запиту і перевірку відповіді API."""

    def __init__(self, endpoint: str, model: str, timeout: float = 120, temperature: float = 0.3):
        self._endpoint = endpoint
        self._model = model
        self._timeout = timeout
        self._temperature = temperature

    @property
    def model(self) -> str:
        return self._model

    def request(self, prompt: str) -> str:
        payload = {
            'model': self._model,
            'messages': [
                {'role': 'system', 'content': 'Ти уважний помічник для аналізу українських текстів. Відповідай українською, без зайвого вступу.'},
                {'role': 'user', 'content': prompt},
            ],
            'stream': False,
            'options': {'temperature': self._temperature},
        }
        try:
            response = requests.post(self._endpoint, json=payload, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.Timeout as exc:
            raise APIClientError('Перевищено час очікування API. Збільште timeout або перевірте модель.') from exc
        except requests.exceptions.ConnectionError as exc:
            raise APIClientError('Немає з’єднання з API. Перевірте, чи запущено Ollama / сервер.') from exc
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else '?'
            detail = (exc.response.text if exc.response is not None else '')[:180].replace('\n', ' ')
            raise APIClientError(f'HTTP {status}: {detail}') from exc
        except requests.exceptions.JSONDecodeError as exc:
            raise APIClientError('API повернув відповідь, яка не є коректним JSON.') from exc
        except requests.exceptions.RequestException as exc:
            raise APIClientError(f'Мережева помилка API: {exc}') from exc

        try:
            content = data['message']['content']
        except (TypeError, KeyError) as exc:
            raise APIClientError('У JSON-відповіді немає поля message.content.') from exc
        if not isinstance(content, str) or not content.strip():
            raise APIClientError('Модель повернула порожню або некоректну відповідь.')
        return content.strip()
