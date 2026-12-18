"""ЛОКАЛЬНИЙ тестовий HTTP API. Це не генеративна модель!"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json
import re


class _DemoHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/api/chat':
            self.send_error(404, 'Unknown endpoint')
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            request = json.loads(self.rfile.read(length).decode('utf-8'))
            prompt = request['messages'][-1]['content']
            if not isinstance(prompt, str):
                raise ValueError('Invalid prompt')
        except (KeyError, ValueError, TypeError, json.JSONDecodeError):
            self.send_error(400, 'Incorrect JSON')
            return
        instruction, _, text = prompt.partition('ТЕКСТ:\n')
        words = re.findall(r'\S+', text)
        if 'ключових слів' in instruction:
            answer = '[ДЕМО — НЕ ШІ] 1. Аналіз; 2. Дані; 3. Інформація; 4. Технології; 5. Результат.'
        elif '3 практичні ідеї' in instruction:
            answer = '[ДЕМО — НЕ ШІ] 1. Уточнити задачу. 2. Визначити показники. 3. Оцінити результат.'
        else:
            answer = '[ДЕМО — НЕ ШІ] Приклад тестової відповіді на текст: ' + ' '.join(words[:10]) + '.'
        data = json.dumps({'model': request.get('model', 'demo'), 'message': {'role': 'assistant', 'content': answer}, 'done': True}, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


class DemoAPIServer:
    """Контекстний менеджер для інтеграційної перевірки справжнього HTTP-запиту."""
    def __enter__(self):
        self._server = ThreadingHTTPServer(('127.0.0.1', 0), _DemoHandler)
        self._thread = Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.url = f'http://127.0.0.1:{self._server.server_address[1]}/api/chat'
        return self

    def __exit__(self, exc_type, exc, tb):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
