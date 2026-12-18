"""Автоматичні тести (без потреби завантажувати LLM)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json
import unittest
from unittest.mock import patch
from requests import Response
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import AppConfig
from data_manager import DatasetError, TextDataset, ResultRepository
from ai_client import AIClient, APIClientError
from analyzer import TextAnalyzer, create_charts
from demo_api import DemoAPIServer
from html_report import HTMLReport


class TestAITool(unittest.TestCase):
    def test_config_invalid_temperature(self):
        with self.assertRaises(ValueError):
            AppConfig(temperature=4).validate()

    def test_json_csv_input_cleaning(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'in.json'
            path.write_text(json.dumps([
                {'id': 1, 'text': '  Один   два  ', 'title': 'Назва'},
                {'id': 2, 'text': '  '},
            ], ensure_ascii=False), encoding='utf-8')
            ds = TextDataset(path)
            entries = ds.load()
            self.assertEqual(entries[0]['text'], 'Один два')
            self.assertEqual(ds.dropped, 1)

    def test_missing_file(self):
        with self.assertRaises(DatasetError):
            TextDataset(Path('definitely_not_exists.csv')).load()

    def test_real_http_request_to_demo_server(self):
        with DemoAPIServer() as server:
            client = AIClient(server.url, 'gemma3:1b', timeout=5)
            reply = client.request('ТЕКСТ:\nПеревірка мережевого запиту')
            self.assertIn('[ДЕМО — НЕ ШІ]', reply)

    def test_invalid_response_json(self):
        response = Response()
        response.status_code = 200
        response._content = b'invalid json'
        with patch('ai_client.requests.post', return_value=response):
            with self.assertRaisesRegex(APIClientError, 'коректним JSON'):
                AIClient('http://127.0.0.1/api/chat', 'demo').request('test')

    def test_demo_uses_instruction(self):
        with DemoAPIServer() as server:
            client = AIClient(server.url, 'demo', timeout=5)
            prompt = TextAnalyzer(client, 'summary', 2000).build_prompt('Приклад ключових слів у тексті.')
            self.assertIn('Приклад тестової відповіді', client.request(prompt))

    def test_connection_error(self):
        with self.assertRaises(APIClientError):
            AIClient('http://127.0.0.1:1/api/chat', 'gemma3:1b', timeout=1).request('test')

    def test_end_to_end(self):
        records = TextDataset(ROOT / 'data/sample_texts.csv').load()[:2]
        with TemporaryDirectory() as tmp:
            with DemoAPIServer() as server:
                results = TextAnalyzer(AIClient(server.url, 'demo', timeout=5), 'summary', 2000).run(records, notify=lambda *x: None)
            self.assertEqual([r['status'] for r in results], ['OK', 'OK'])
            repo = ResultRepository(Path(tmp))
            self.assertTrue(repo.save(results)[0].is_file())
            self.assertTrue(create_charts(results, Path(tmp))[0].is_file())
            report = HTMLReport(Path(tmp)).create(results, 'demo', 'demo', 0)
            self.assertTrue(report.is_file())
            self.assertIn('Тестовий HTTP-сервер', report.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
