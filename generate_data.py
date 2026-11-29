"""Генератор синтетического графа и списка площадок под датчики."""
import argparse
import json
from pathlib import Path
from random import Random

from experiment_io import write_json


def generate(seed):
    rng = Random(seed)
    width, height = 6, 4
    nodes = [{"id": y * width + x, "x": x, "y": y} for y in range(height) for x in range(width)]
    edges = []
    for y in range(height):
        for x in range(width):
            node = y * width + x
            if x + 1 < width:
                edges.append((node, node + 1))
            # Горизонтальные цепочки связаны вертикально как минимум по левому краю.
            if y + 1 < height and (x == 0 or rng.random() < 0.8):
                edges.append((node, node + width))
    candidates = []
    for node in sorted(rng.sample(range(len(nodes)), 16)):
        radius = 2 if rng.random() < 0.38 else 1
        candidates.append({"node": node, "radius": radius,
                           "cost": rng.randint(4, 14) + 6 * (radius - 1)})
    return {"seed": seed, "nodes": nodes, "edges": edges, "sites": candidates}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.seed is None:
        settings = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
        args.seed = settings["data_seed"]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, generate(args.seed))


if __name__ == "__main__":
    main()
