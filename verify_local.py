"""Перевірка Gemma 3 на робочому ПК. Зберігає конфігурацію та результати запиту."""
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:11434'
MODEL = 'gemma3:1b'
LOCAL_HTTP = build_opener(ProxyHandler({}))
HARDWARE_QUERY = """
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
$cpu = Get-CimInstance Win32_Processor -ErrorAction Stop
$gpu = Get-CimInstance Win32_VideoController -ErrorAction Stop
$ram = (Get-CimInstance Win32_PhysicalMemory -ErrorAction Stop | Measure-Object Capacity -Sum).Sum
[pscustomobject]@{
  os = $os.Caption
  os_build = $os.BuildNumber
  cpu = @($cpu | ForEach-Object { $_.Name.Trim() })
  installed_ram_gib = [math]::Round($ram / 1GB, 2)
  gpu = @($gpu | ForEach-Object { $_.Name })
} | ConvertTo-Json -Compress
"""


def get_local(path):
    with LOCAL_HTTP.open(BASE + path, timeout=5) as response:
        return json.load(response)


def windows_hardware():
    output = subprocess.run(
        ['powershell.exe', '-NoProfile', '-Command', HARDWARE_QUERY],
        capture_output=True, check=True, timeout=40,
    )
    return json.loads(output.stdout.decode('utf-8-sig'))


def ollama_program():
    def find_program():
        name = shutil.which('ollama')
        if name:
            return name
        default = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Ollama' / 'ollama.exe'
        return str(default) if default.is_file() else None

    binary = find_program()
    if binary:
        return binary
    if shutil.which('winget'):
        print('Встановлення Ollama з пакета Ollama.Ollama у WinGet.', flush=True)
        subprocess.run(['winget', 'install', '--id', 'Ollama.Ollama', '--exact', '--source', 'winget'])
        binary = find_program()
    if not binary:
        raise RuntimeError('Встановіть Ollama з https://ollama.com/download/windows та повторіть запуск.')
    return binary


def wait_for_service():
    for _ in range(45):
        try:
            return get_local('/api/version')['version']
        except (OSError, URLError):
            time.sleep(1)
    raise RuntimeError('Служба Ollama не відповідає на 127.0.0.1:11434. Відкрийте Ollama з меню «Пуск».')


def run():
    if os.name != 'nt':
        raise RuntimeError('Цей сценарій збору характеристик призначено для Windows.')
    cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    if cfg['model'] != MODEL or cfg['api_url'] != BASE + '/api/chat':
        raise RuntimeError('Для перевірки виберіть gemma3:1b та локальну адресу у config.json.')
    stamp = datetime.now().astimezone()
    out = ROOT / 'runs' / (stamp.strftime('%Y%m%d-%H%M%S') + '-' + uuid4().hex[:6])
    out.mkdir(parents=True)
    proof = {'started_at': stamp.isoformat(timespec='seconds'), 'mode': 'ollama',
             'model': MODEL, 'endpoint': cfg['api_url'], 'python': platform.python_version(),
             'task': 'summary', 'temperature': cfg['temperature'], 'timeout_s': cfg['timeout'],
             'max_chars': cfg['max_chars'], 'status': 'ERROR'}
    process = None
    receipt = out / 'local_run.json'
    try:
        proof['hardware'] = windows_hardware()
        executable = ollama_program()
        env = dict(os.environ, OLLAMA_HOST='127.0.0.1:11434')
        try:
            proof['ollama_version'] = get_local('/api/version')['version']
        except (OSError, URLError):
            process = subprocess.Popen([executable, 'serve'], env=env, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
            proof['ollama_version'] = wait_for_service()
        models = get_local('/api/tags')['models']
        if not any(item['name'] == MODEL for item in models):
            print('Завантаження моделі gemma3:1b.', flush=True)
            subprocess.run([executable, 'pull', MODEL], env=env, check=True)
            models = get_local('/api/tags')['models']
        installed = next((item for item in models if item['name'] == MODEL), None)
        if installed is None:
            raise RuntimeError('Gemma 3 відсутня у списку встановлених моделей.')
        proof['installed_model'] = {key: installed.get(key) for key in ('name', 'digest', 'size', 'details')}
        args = [sys.executable, str(ROOT / 'main.py'), '--mode', 'ollama', '--task', 'summary',
                '--input', 'data/sample_texts.csv', '--max-items', '4', '--output', str(out), '--no-menu']
        completed = subprocess.run(args, cwd=ROOT, env=env)
        rows_file = out / 'analysis_results.json'
        rows = json.loads(rows_file.read_text(encoding='utf-8')) if rows_file.exists() else []
        proof['records'] = [{key: row[key] for key in ('id', 'title', 'answer', 'status', 'error', 'seconds')}
                            for row in rows]
        try:
            active = get_local('/api/ps').get('models', [])
            proof['loaded_models'] = [{k: m.get(k) for k in ('name', 'size', 'size_vram')} for m in active]
        except (OSError, ValueError):
            pass
        if completed.returncode or len(rows) != 4 or not all(r['status'] == 'OK' and r['answer'] for r in rows):
            raise RuntimeError('Частина запитів завершилася помилкою. Подробиці збережено у протоколі.')
        proof['status'] = 'OK'
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        proof['error'] = str(exc)
        raise
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        proof['finished_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
        receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Протокол: {receipt}', flush=True)


if __name__ == '__main__':
    try:
        run()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'Помилка: {error}', file=sys.stderr)
        raise SystemExit(1)
