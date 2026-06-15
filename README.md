# jsample-cli

Deterministic JSONL sampling for small dataset experiments. The CLI keeps the same rows for a seed, reports label balance, and can write train/validation/test splits.

## Quick start

```sh
git clone https://github.com/ol-t/jsample-cli
cd jsample-cli
python jsample.py data.jsonl --n 500 --seed 42
```

The default output goes to `out/sample.jsonl`; the JSON balance report is printed to stdout.

## Flags

| Flag | Default | Purpose |
| --- | --- | --- |
| `data` | required | Input JSONL file with one object per line. |
| `--n` | `500` | Number of records to sample. |
| `--seed` | `42` | Seed for sampling and splitting. |
| `--label-key` | `label` | Field used for balance counts. |
| `--stratified` | off | Allocate sample slots across labels. |
| `--split` | off | Write `train.jsonl`, `validation.jsonl`, and `test.jsonl`. |
| `--out-dir` | `out` | Directory for sampled files. |
| `--report` | stdout | Path for the JSON report. |
| `--sqlite` | off | Write sample label counts to a SQLite file. |

Exit codes: `0` on success, `2` for bad arguments, unreadable input, or invalid JSONL.

## Sample input

`data.jsonl`:

```json
{"host":"bastion","label":"edge","text":"Host bastion\\n  HostName 10.0.0.5"}
{"host":"db-primary","label":"internal","text":"Host db-primary\\n  User deploy"}
{"host":"cache-01","label":"internal","text":"Host cache-01\\n  Port 2222"}
```

Command:

```sh
python jsample.py data.jsonl --n 2 --seed 7 --stratified --report report.json
```

Sample report shape:

```json
{
  "seed": 7,
  "input_count": 3,
  "sample_count": 2,
  "sample_labels": {
    "edge": {"count": 1, "share": 0.5},
    "internal": {"count": 1, "share": 0.5}
  }
}
```

## Tests

```sh
python -m unittest discover -s tests -v
```

Malformed lines stop the run with the file name and line number. Blank lines are skipped. Splits are shuffled with the same seed, so rerunning the command is repeatable.
