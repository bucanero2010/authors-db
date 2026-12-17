"""Prepare the reference sample for manual validation.

Writes data/input/gold_sample.csv (expected_* columns left empty on purpose) and a review
sheet in _working/gold_review.md. The sheet lists Wikidata search hits for each name in
search order, with no pipeline output, so the reviewer is not biased by it.
Holdout: 30 random `person` rows (seed 42), excluding dev rows. Dev: 30 hard cases.
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from authors_db import config, seed  # noqa: E402
from authors_db.candidates.wikidata import WikidataGenerator  # noqa: E402
from authors_db.http import HttpClient  # noqa: E402

DEV_NAMES = [
    "Juan Manuel", "Thomas Mann", "Ma Jian", "Santa Teresa", "Juan Ruiz", "Gabo", "Clarín",
    "Dostoyevsky", "Winston Churchill", "Henry James", "James Baldwin", "Richard Ford",
    "Nguyễn Du", "David Mitchell", "John Gardner", "Michael Jackson", "Carlos Dickens",
    "Guillermo Shakespeare", "Encarnación Aragoneses", "Almudena Grandes", "H. Bustos Domecq",
    "Ellis Bell", "Фёдор Достоевский", "Lucila Godoy Alcayaga", "Tom Wolfe", "Thomas Wolfe",
    "Alexandre Dumas fils", "Camilo José Cela Conde", "Mary Wollstonecraft Godwin",
    "Carmen Mola",
]
HINTS = {"Winston Churchill": "Q8016", "Henry James": "Q170509", "Carlos Dickens": "Q5686",
         "Guillermo Shakespeare": "Q692"}


def main() -> None:
    seeds = {s.seed_id: s for s in seed.load_seed()}
    by_raw: dict[str, int] = {}
    for s in seeds.values():
        by_raw.setdefault(s.raw_name, s.seed_id)
    missing = [n for n in DEV_NAMES if n not in by_raw]
    if missing:
        sys.exit(f"names not in seed: {missing}")
    dev_ids = [by_raw[n] for n in DEV_NAMES]
    pool = sorted(i for i, s in seeds.items() if s.seed_class == seed.PERSON and i not in dev_ids)
    hold_ids = sorted(random.Random(42).sample(pool, 30))

    gen = WikidataGenerator(HttpClient())
    plan = [(i, "dev") for i in dev_ids] + [(i, "holdout") for i in hold_ids]
    lines = ["# Hoja de revisión de la muestra de referencia\n",
             "Para cada fila: abre los enlaces, decide la verdad esperada y rellénala en "
             "`data/input/gold_sample.csv` (`expected_status` = matched | ambiguous | "
             "not_found | not_an_author; `expected_qid` solo si matched). Los candidatos "
             "salen de la búsqueda de Wikidata en su orden, sin resultado del pipeline; "
             "puede que el autor correcto no esté entre ellos.\n"]
    rows = []
    for n, (sid, split) in enumerate(plan, 1):
        s = seeds[sid]
        hits, seen = [], set()
        for lang in ("es", "en"):
            for h in gen._search(s.normalized_name, lang, 6):
                if h["id"] not in seen:
                    seen.add(h["id"])
                    hits.append(h)
        ents = gen.fetch_entities([h["id"] for h in hits], config.SEARCH_LANGUAGES) if hits else {}
        hint = f" — pista del revisor: {HINTS[s.raw_name]}" if s.raw_name in HINTS else ""
        lines.append(f"\n## {n}. [{split}] seed_id {sid}: «{s.raw_name}»{hint}\n")
        for h in hits:
            e = ents.get(h["id"], {})
            lab = (e.get("labels", {}).get("en") or e.get("labels", {}).get("es") or {}).get(
                "value", h.get("label", ""))
            desc = (e.get("descriptions", {}).get("en") or e.get("descriptions", {}).get("es")
                    or {}).get("value", h.get("description", ""))
            lines.append(f"- [{h['id']}](https://www.wikidata.org/wiki/{h['id']}) {lab} — {desc}")
        if not hits:
            lines.append("- (sin resultados de búsqueda)")
        rows.append([sid, s.raw_name, split, "", ""])

    out = ROOT / "data" / "input" / "gold_sample.csv"
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["seed_id", "raw_name", "split", "expected_status", "expected_qid"])
        w.writerows(rows)
    sheet = ROOT.parent / "_working" / "gold_review.md"
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(len(rows), "rows ->", out, "and", sheet)


if __name__ == "__main__":
    main()
