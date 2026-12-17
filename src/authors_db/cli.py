"""Command line: `python -m authors_db run|report`."""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from collections import Counter

from authors_db import chain, config, export, seed, store
from authors_db import overrides as ov
from authors_db.candidates.wikidata import WikidataGenerator
from authors_db.extract import collect_label_ids, notable_work_ids
from authors_db.http import HttpClient

log = logging.getLogger("authors_db")


def git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=config.ROOT,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip() or None


def run(offline: bool = False, limit: int | None = None) -> dict:
    http = HttpClient(offline=offline)
    generator = WikidataGenerator(http)
    rows = seed.load_seed()
    if limit:
        rows = rows[:limit]
    overrides = ov.load_overrides()
    report = chain.OverrideReport()

    resolutions: list[chain.Resolution] = []
    for index, row in enumerate(rows, start=1):
        resolutions.extend(chain.resolve_row(row, [generator], overrides, report))
        if index % 25 == 0:
            log.info("resolved %d/%d rows", index, len(rows))

    targets = store.enrichment_targets(resolutions)
    label_ids = [q for cand, _ in targets.values() for q in collect_label_ids(cand.entity)]
    labels = generator.fetch_labels(label_ids)
    work_ids = [
        work
        for cand, confirmed in targets.values()
        if confirmed
        for work in notable_work_ids(cand.entity)
    ]
    titles = generator.fetch_titles(work_ids)
    records = store.build_records(resolutions, labels.get, titles.get)

    previous = store.Store.snapshot(config.DB_PATH) if not limit else {}
    db = store.Store()
    db.save(rows, resolutions, records)
    changes = db.diff_against(previous) if previous else []
    counts = export.export_all(db.conn)

    status = Counter(r.decision.status for r in resolutions)
    metrics = {
        "rows": len(rows),
        "resolutions": len(resolutions),
        "status": dict(sorted(status.items())),
        "exports": counts,
        "http": {host: dict(v) for host, v in sorted(http.stats.items())},
        "overrides_applied": dict(report.applied),
        "overrides_stale": report.stale,
    }
    metrics["rows_changed_vs_previous_run"] = len(changes)
    run_id = db.record_run(git_sha(), metrics, config.PIPELINE_VERSION)
    db.record_changes(run_id, changes)
    db.close()
    for stale in report.stale:
        log.warning("stale override: %s", stale)
    log.info("done: %s", metrics)
    return metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="authors_db")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="resolve the seed, enrich and export")
    run_parser.add_argument("--offline", action="store_true", help="use only the HTTP cache")
    run_parser.add_argument("--limit", type=int, help="process only the first N seed rows")
    sub.add_parser("report", help="write the quality report and metrics.json")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.command == "run":
        run(offline=args.offline, limit=args.limit)
        return 0
    if args.command == "report":
        from authors_db import report as report_module

        report_module.write_report()
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
