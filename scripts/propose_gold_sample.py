"""Build data/input/gold_sample_proposal.csv (NOT validated; a person must review it).

60 rows: 30 random (seed 42) and 30 hard cases from the plan. For each row the proposed
expected value comes from the top Wikidata search hit (random rows) or from the intended
outcome of the case (hard rows); the rationale quotes what Wikidata returns so a reviewer can
check it. Where the pipeline result differs, the rationale says so.
"""

from __future__ import annotations

import csv
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from authors_db import config, seed  # noqa: E402
from authors_db.candidates.wikidata import WikidataGenerator, year_of  # noqa: E402
from authors_db.http import HttpClient  # noqa: E402

# (raw seed name, expected qid or status, short reason for the expectation)
HARD = [
    ("Ellis Bell", "Q80137", "pseudonym of Emily Bronte"),
    ("J. D. Robb", "Q231356", "pseudonym of Nora Roberts"),
    ("Фёдор Достоевский", "Q991", "Cyrillic form of Dostoevsky"),
    ("Dostoyevsky", "Q991", "transliteration variant"),
    ("Lucila Godoy Alcayaga", "Q80871", "real name of Gabriela Mistral"),
    ("Encarnación Aragoneses", "Q5359012", "real name of Elena Fortun"),
    ("Ellery Queen", "Q586362", "collective pseudonym with its own item"),
    ("Tom Wolfe", "Q216195", "not Thomas Wolfe"),
    ("Thomas Wolfe", "Q314256", "not Tom Wolfe"),
    ("Alexandre Dumas fils", "Q169150", "the son, not the father"),
    ("Camilo José Cela Conde", "Q8256275", "not Camilo Jose Cela"),
    ("Camilo José Cela", "Q132589", "not Cela Conde"),
    ("Henry James Sr.", "ambiguous", "father of the novelist; check Wikidata"),
    ("Michael Jackson", "ambiguous", "singer is not a writer; writer namesakes exist"),
    ("John Gardner", "ambiguous", "two novelists with the same name"),
    ("Shelley", "ambiguous", "Mary or Percy Bysshe"),
    ("Machado", "ambiguous", "Antonio, Manuel or Machado de Assis"),
    ("Juan Ruiz", "ambiguous", "Arcipreste de Hita or other"),
    ("Anónimo", "not_an_author", "placeholder"),
    ("VV.AA.", "not_an_author", "placeholder"),
    ("Real Academia Española", "not_an_author", "organization"),
    ("Lonely Planet", "not_an_author", "organization"),
    ("Tomás Ibarrola Sáenz", "not_found", "no Wikidata or Open Library result"),
    ("Lucía Benavente Ortuño", "not_found", "no Wikidata or Open Library result"),
    ("Julio Cortázar (traductor)", "Q44285", "role in parentheses; the author"),
    ("Goethe, Johann Wolfgang von", "Q5879", "catalogue format"),
    ("Dumas, Alexandre, 1802-1870", "Q38337", "catalogue format with years"),
    ("Carmen Mola", "Q99653031", "collective pseudonym with its own item"),
    ("Álvaro de Campos", "Q8076778", "heteronym with its own item"),
    ("Mary Wollstonecraft Godwin", "Q47152", "birth name of Mary Shelley"),
]


def describe(generator: WikidataGenerator, qid: str) -> str:
    entity = generator.fetch_entities([qid], config.SEARCH_LANGUAGES).get(qid)
    if not entity:
        return f"{qid}: no entity returned"
    label = (entity.get("labels", {}).get("en") or entity.get("labels", {}).get("es") or {}).get(
        "value"
    )
    desc = (
        entity.get("descriptions", {}).get("en") or entity.get("descriptions", {}).get("es") or {}
    ).get("value")
    years = f"{year_of(entity, 'P569')}-{year_of(entity, 'P570')}"
    return f"{qid} = {label} ({desc}; {years}; {len(entity.get('sitelinks', {}))} sitelinks)"


def main() -> None:
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    generator = WikidataGenerator(HttpClient())
    seeds = {s.seed_id: s for s in seed.load_seed()}
    by_raw = {}
    for s in seeds.values():
        by_raw.setdefault(s.raw_name, s.seed_id)

    def pipeline(seed_id: int) -> str:
        r = conn.execute(
            "SELECT r.status, a.qid FROM resolutions r LEFT JOIN authors a ON a.author_id ="
            " r.author_id WHERE r.seed_id = ? AND r.part_no = 0",
            (seed_id,),
        ).fetchone()
        return r["qid"] if r["status"] == "matched" else r["status"]

    hard_ids = []
    rows = []
    for raw, expected, why in HARD:
        seed_id = by_raw[raw]
        hard_ids.append(seed_id)
        got = pipeline(seed_id)
        note = "" if got == expected else f" | PIPELINE DIFFERS: {got}"
        detail = describe(generator, expected) if expected.startswith("Q") else "n/a"
        rows.append([seed_id, raw, "hard", expected, f"{why}. Wikidata: {detail}{note}"])

    pool = [i for i, s in seeds.items() if s.seed_class != seed.EMPTY and i not in hard_ids]
    for seed_id in sorted(random.Random(42).sample(pool, 30)):
        s = seeds[seed_id]
        hits = generator._search(s.normalized_name, "es")
        top = hits[0]["id"] if hits else None
        if top is None:
            expected, why = "not_found", "no Wikidata search hit"
        else:
            expected, why = top, "top Wikidata search hit (es); " + describe(generator, top)
        got = pipeline(seed_id)
        note = "" if got == expected else f" | PIPELINE DIFFERS: {got}"
        rows.append([seed_id, s.raw_name, "random", expected, why + note])

    out = ROOT / "data" / "input" / "gold_sample_proposal.csv"
    with open(out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["seed_id", "raw_name", "group", "expected_qid_or_status", "rationale"])
        writer.writerows(rows)
    print(len(rows), "rows ->", out)


if __name__ == "__main__":
    main()
