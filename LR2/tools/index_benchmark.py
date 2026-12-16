"""Вимірювання планів виконання запитів до і після створення індексів (ЛР2).

Для кожного етапу (stage) виконуються підготовчі SQL-команди (створення
або видалення індексів, ANALYZE), після чого кожен запит запускається
EXPLAIN (ANALYZE, BUFFERS) кілька разів. Фіксуються медіанний час
виконання, вузли плану (Seq Scan / Index Scan / Bitmap ...) та кількість
прочитаних буферів. Результати зберігаються у results/index_benchmark.md
і results/plans/*.txt.

Запуск із кореня проєкту:  python -m tools.index_benchmark
"""
from __future__ import annotations

import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg  # noqa: E402

from app.config import get_conninfo  # noqa: E402
from tools.index_cases import QUERIES, STAGES, REPEATS  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "results"


def explain(cur, sql: str) -> tuple[float, str, int, str]:
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql)
    plan = "\n".join(r[0] for r in cur.fetchall())
    ms = float(re.search(r"Execution Time: ([\d.]+) ms", plan).group(1))
    first_buffers = next((l for l in plan.split("\n") if "Buffers:" in l), "")
    total = sum(int(x) for x in re.findall(r"(?:hit|read)=(\d+)", first_buffers))
    nodes = []
    for line in plan.split("\n"):
        m = re.search(r"(Parallel Seq Scan|Seq Scan|Index Only Scan|Index Scan|"
                      r"Bitmap Index Scan|Bitmap Heap Scan)(?: using (\S+))?(?: on (\S+))?", line)
        if not m:
            continue
        kind, using, on = m.groups()
        idx = using or (on if kind == "Bitmap Index Scan" else None)
        nodes.append(f"{kind}{' (' + idx + ')' if idx else ''}")
    return ms, plan, total, ", ".join(dict.fromkeys(nodes)) or "—"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    (OUT / "plans").mkdir(exist_ok=True)
    ci = get_conninfo()
    lines = ["# Результати вимірювань індексів", ""]
    with psycopg.connect(**ci, autocommit=True) as conn, conn.cursor() as cur:
        for stage in STAGES:
            for cmd in stage["setup"]:
                cur.execute(cmd)
            lines += [f"## Етап: {stage['title']}", ""]
            for probe in stage.get("probe", []):
                cur.execute(probe)
                cols = [d.name for d in cur.description]
                data = cur.fetchall()
                print(f"[{stage['key']}] probe: " + "; ".join(", ".join(map(str, r)) for r in data))
                lines += ["```", probe, " | ".join(cols)] + [" | ".join(map(str, r)) for r in data] + ["```", ""]
            lines += ["| Запит | Медіана, мс | Буферів | Вузли плану |", "|---|---|---|---|"]
            for q in QUERIES:
                if stage["key"] not in q["stages"]:
                    continue
                cur.execute(q["sql"])
                rows = cur.fetchall()
                times, plan, buffers, nodes = [], "", 0, ""
                for _ in range(REPEATS):
                    ms, plan, buffers, nodes = explain(cur, q["sql"])
                    times.append(ms)
                med = statistics.median(times)
                lines.append(f"| {q['key']} | {med:.3f} | {buffers} | {nodes} |")
                (OUT / "plans" / f"{stage['key']}__{q['key']}.txt").write_text(
                    f"-- {q['title']}\n{q['sql'].strip()}\n\n-- рядків результату: {len(rows)}\n"
                    f"-- час (мс) по запусках: {', '.join(f'{t:.3f}' for t in times)}\n\n{plan}\n",
                    encoding="utf-8")
                print(f"[{stage['key']}] {q['key']:<14} median={med:9.3f} ms  buffers={buffers:<6} {nodes}")
            lines.append("")
        for cmd in getattr(sys.modules["tools.index_cases"], "INFO", []):
            cur.execute(cmd)
            cols = [d.name for d in cur.description]
            lines += ["```", cmd, " | ".join(cols)] + [" | ".join(map(str, r)) for r in cur.fetchall()] + ["```", ""]
    (OUT / "index_benchmark.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Збережено: {OUT / 'index_benchmark.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
