"""Формування підсумкового HTML-звіту з даними, показниками та графіками."""
from pathlib import Path
from html import escape
from datetime import datetime
import pandas as pd


class HTMLReport:
    def __init__(self, outdir: Path):
        self._outdir = Path(outdir)

    def create(self, results: list[dict], run_mode: str, model: str, dropped: int) -> Path:
        df = pd.DataFrame(results)
        successes = int((df['status'] == 'OK').sum())
        avg_time = float(df['seconds'].mean())
        rows = '\n'.join(
            '<tr>'
            f'<td>{escape(str(row["id"]))}</td>'
            f'<td>{escape(str(row["title"]))}</td>'
            f'<td>{escape(str(row["status"]))}</td>'
            f'<td>{escape(str(row["source_words"]))}</td>'
            f'<td>{escape(str(row["answer_words"]))}</td>'
            f'<td>{escape(str(row["seconds"]))}</td>'
            '</tr>' for row in results
        )
        answer_items = '\n'.join(
            '<article class="answer">'
            f'<h3>{escape(str(row["id"]))}. {escape(str(row["title"]))}</h3>'
            f'<p>{escape(str(row["answer"] or row["error"]))}</p>'
            '</article>' for row in results
        )
        mode_label = 'Тестовий HTTP-сервер' if run_mode == 'demo' else f'Ollama · {model}'
        html = f'''<!doctype html><html lang="uk"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Звіт аналізу текстів</title>
<style>
body{{font-family:Arial,sans-serif;color:#18273e;background:#f5f7fa;margin:0;padding:28px}} main{{max-width:1150px;margin:auto}}
h1{{color:#132b52;margin:4px 0 8px}} .sub{{color:#536780}} .notice{{background:#fff1d6;border-left:5px solid #e9a22b;padding:12px 18px;border-radius:6px;margin:18px 0}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:23px 0}} .stat{{background:#fff;border-radius:10px;padding:18px;box-shadow:0 2px 8px #e5eaf1}} .stat b{{display:block;font-size:27px;color:#124d9a}} .stat small{{color:#5f7189}}
section{{background:white;border-radius:12px;padding:20px;margin:20px 0;box-shadow:0 2px 10px #e6ecf4}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #e1e6ef;text-align:left;padding:11px;font-size:14px}}th{{background:#eaf1f9;color:#213859}}.charts{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}.charts img{{max-width:100%}}.answer{{border-top:1px solid #e1e6ef;padding:10px 0}}.answer p{{white-space:pre-wrap;line-height:1.6}}
@media(max-width:800px){{.stats,.charts{{grid-template-columns:1fr 1fr}}}}@media(max-width:540px){{.stats,.charts{{grid-template-columns:1fr}}}}
</style></head><body><main>
<p class="sub">СумДУ · Практичні роботи 10–12 · Варіант 14</p>
<h1>AI Text Lab — звіт виконання</h1><p class="sub">Сформовано: {datetime.now().astimezone().strftime('%d.%m.%Y %H:%M %z')}</p>
<div class="notice"><strong>Режим виконання:</strong> {escape(mode_label)}. {('Сервер повертає відповідь за фіксованим шаблоном.' if run_mode == 'demo' else 'Статус кожного запиту наведено в таблиці.')}</div>
<div class="stats"><div class="stat"><b>{len(df)}</b><small>Всього записів</small></div><div class="stat"><b>{successes}</b><small>Успішно</small></div><div class="stat"><b>{avg_time:.3f} с</b><small>Середній час</small></div><div class="stat"><b>{dropped}</b><small>Відкинуто порожніх</small></div></div>
<section><h2>Зведена таблиця</h2><table><thead><tr><th>ID</th><th>Тема</th><th>Статус</th><th>Слів до</th><th>Слів після</th><th>Час, с</th></tr></thead><tbody>{rows}</tbody></table></section>
<section><h2>Візуалізації</h2><div class="charts"><img src="chart_words.png" alt="Кількість слів"><img src="chart_time.png" alt="Час виконання"></div></section>
<section><h2>Отримані відповіді</h2>{answer_items}</section>
<p class="sub">Додаткові формати: analysis_results.csv, analysis_results.json.</p>
</main></body></html>'''
        dest = self._outdir / 'report.html'
        dest.write_text(html, encoding='utf-8')
        return dest
