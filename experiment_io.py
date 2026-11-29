"""Общие операции экспериментального сценария."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median, stdev


def arguments(directory, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", type=Path, default=directory / "config.json")
    parser.add_argument("--out", type=Path, default=directory / "results")
    parser.add_argument("--seed", type=int, help="Один seed поиска вместо полной серии")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.seed is not None:
        config["seeds"] = [args.seed]
        if args.out == directory / "results":
            args.out = directory / f"run_{args.seed}"
    args.out.mkdir(parents=True, exist_ok=True)
    return args.out, config


def write_csv(path, rows):
    rows = list(rows)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def statistics(values, lower_is_better=True):
    values = list(values)
    return {
        "best": min(values) if lower_is_better else max(values),
        "mean": mean(values),
        "median": median(values),
        "std_sample": stdev(values) if len(values) > 1 else None,
        "worst": max(values) if lower_is_better else min(values),
    }


def chart_style():
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": "#1a2f46",
        "text.color": "#1a2f46",
        "grid.color": "#dfe6ee",
        "grid.alpha": 0.8,
        "savefig.dpi": 190,
    })
