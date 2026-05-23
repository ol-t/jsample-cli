#!/usr/bin/env python3
"""Sample JSONL datasets with a fixed seed and report label balance."""

import argparse
import json
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

Record = dict[str, Any]


def read_jsonl(path: Path) -> list[Record]:
    """Read non-empty JSONL lines, rejecting non-object records."""
    records: list[Record] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc.msg}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_no}: expected a JSON object")
            records.append(item)
    return records


def label_of(record: Record, label_key: str) -> str:
    """Return a stable string label, including missing labels."""
    value = record.get(label_key, "<missing>")
    return str(value)


def label_balance(records: Iterable[Record], label_key: str) -> dict[str, dict[str, float | int]]:
    """Count labels and return counts plus shares."""
    counts = Counter(label_of(record, label_key) for record in records)
    total = sum(counts.values())
    balance: dict[str, dict[str, float | int]] = {}
    for label, count in sorted(counts.items()):
        share = count / total if total else 0.0
        balance[label] = {"count": count, "share": round(share, 6)}
    return balance


def sample_records(records: list[Record], n: int, seed: int, label_key: str, stratified: bool) -> list[Record]:
    """Return a deterministic sample, optionally balanced by label."""
    if n < 0:
        raise ValueError("sample size must be zero or greater")
    if n >= len(records):
        return list(records)
    rng = random.Random(seed)
    if not stratified:
        return rng.sample(records, n)
    groups: dict[str, list[Record]] = {}
    for record in records:
        groups.setdefault(label_of(record, label_key), []).append(record)
    labels = sorted(groups)
    base = n // len(labels) if labels else 0
    remainder = n % len(labels) if labels else 0
    picked: list[Record] = []
    for index, label in enumerate(labels):
        quota = base + (1 if index < remainder else 0)
        group = groups[label]
        quota = min(quota, len(group))
        picked.extend(rng.sample(group, quota))
    if len(picked) < n:
        chosen = {id(record) for record in picked}
        pool = [record for record in records if id(record) not in chosen]
        picked.extend(rng.sample(pool, min(n - len(picked), len(pool))))
    return picked[:n]


def split_records(records: list[Record], seed: int, ratios: tuple[float, float, float] = (0.8, 0.1, 0.1)) -> dict[str, list[Record]]:
    """Shuffle once and split into train, validation, and test lists."""
    if any(ratio < 0 for ratio in ratios) or abs(sum(ratios) - 1.0) > 1e-9:
        raise ValueError("split ratios must be non-negative and sum to 1")
    shuffled = list(records)
    random.Random(seed).shuffle(shuffled)
    total = len(shuffled)
    train_end = int(total * ratios[0])
    validation_end = train_end + int(total * ratios[1])
    return {
        "train": shuffled[:train_end],
        "validation": shuffled[train_end:validation_end],
        "test": shuffled[validation_end:],
    }


def write_jsonl(path: Path, records: Iterable[Record]) -> None:
    """Write records as compact sorted JSON lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def build_report(records: list[Record], sample: list[Record], label_key: str, seed: int) -> dict[str, Any]:
    """Build the JSON report printed or written by the CLI."""
    return {
        "seed": seed,
        "input_count": len(records),
        "sample_count": len(sample),
        "input_labels": label_balance(records, label_key),
        "sample_labels": label_balance(sample, label_key),
    }


def write_report(path: Path, report: dict[str, Any]) -> None:
    """Write the report as pretty JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_sqlite(path: Path, report: dict[str, Any]) -> None:
    """Store sample label counts in a small SQLite table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS labels ("
            "label TEXT PRIMARY KEY, count INTEGER NOT NULL, share REAL NOT NULL)"
        )
        connection.execute("DELETE FROM labels")
        rows = [
            (label, values["count"], values["share"])
            for label, values in report["sample_labels"].items()
        ]
        connection.executemany("INSERT INTO labels(label, count, share) VALUES(?, ?, ?)", rows)
        connection.commit()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI options for sampling and reporting."""
    parser = argparse.ArgumentParser(prog="jsample", description="Sample JSONL datasets deterministically.")
    parser.add_argument("data", type=Path, help="input JSONL file")
    parser.add_argument("--n", type=int, default=500, help="sample size")
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    parser.add_argument("--label-key", default="label", help="field used for balance reporting")
    parser.add_argument("--stratified", action="store_true", help="balance sample by label")
    parser.add_argument("--split", action="store_true", help="also write train, validation, and test files")
    parser.add_argument("--out-dir", type=Path, default=Path("out"), help="output directory")
    parser.add_argument("--report", type=Path, help="write JSON report to this path")
    parser.add_argument("--sqlite", type=Path, help="write sample label counts to SQLite")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the sampler and return a process exit code."""
    args = parse_args(argv)
    if args.n < 0:
        print("error: --n must be zero or greater", file=sys.stderr)
        return 2
    try:
        records = read_jsonl(args.data)
        sample = sample_records(records, args.n, args.seed, args.label_key, args.stratified)
        report = build_report(records, sample, args.label_key, args.seed)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        write_jsonl(args.out_dir / "sample.jsonl", sample)
        if args.split:
            parts = split_records(records, args.seed)
            for name, part in parts.items():
                write_jsonl(args.out_dir / f"{name}.jsonl", part)
        if args.report:
            write_report(args.report, report)
        else:
            print(json.dumps(report, indent=2, sort_keys=True))
        if args.sqlite:
            write_sqlite(args.sqlite, report)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
