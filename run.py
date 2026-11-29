"""Воспроизводит серии оптимизации, фронты и схемы размещения датчиков."""
import json
from pathlib import Path
from time import perf_counter

from algorithm import SensorProblem, exact_front, hypervolume, nsga_two, pareto_front, weighted_ga
from experiment_io import arguments, chart_style, statistics, write_csv, write_json

METHODS = {"nsga2": "NSGA-II", "weighted": "Взвешенная сумма", "exact": "Точный фронт"}
COLORS = {"nsga2": "#168879", "weighted": "#a55721", "exact": "#627286"}


def row_for(goals, mask, problem):
    return {"cost": goals[0], "coverage": problem.n - goals[1],
            "worst_coverage": problem.n - goals[2], "mask": mask,
            "sensor_nodes": " ".join(map(str, problem.describe(mask)["sensor_nodes"]))}


def representative_solutions(front, problem):
    low = tuple(min(row[i] for row in front) for i in range(3))
    range_by_goal = tuple(max(1, max(row[i] for row in front) - low[i]) for i in range(3))
    affordable = min(front, key=lambda row: (row[0], row[2], row[1]))
    resilient = min(front, key=lambda row: (row[2], row[1], row[0]))
    compromise = min((row for row in front if row not in (affordable, resilient)),
                     key=lambda row: sum(((val - ideal) / width) ** 2
                                         for val, ideal, width in zip(row, low, range_by_goal)))
    return {name: problem.describe(front[row]) for name, row in
            (("affordable", affordable), ("compromise", compromise), ("resilient", resilient))}


def export_plots(out, fronts, reps, problem, first_seed):
    chart_style()
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(1, 3, figsize=(10.4, 3.4), layout="constrained")
    labels = ("Стоимость, усл. ед.", "Покрыто вершин", "При худшем отказе")
    projections = ((0, 1), (0, 2), (1, 2))
    markers = {"exact": ("o", 41), "nsga2": ("x", 23), "weighted": ("+", 17)}
    for axis, (a, b) in zip(axes, projections):
        for method in ("exact", "nsga2", "weighted"):
            points = [(goal[0], problem.n - goal[1], problem.n - goal[2]) for goal in fronts[method]]
            marker, size = markers[method]
            kwargs = ({"facecolors": "none", "edgecolors": COLORS[method], "alpha": 0.7}
                      if method == "exact" else {"color": COLORS[method]})
            axis.scatter([p[a] for p in points], [p[b] for p in points], marker=marker,
                         s=size, linewidths=1.0, label=METHODS[method], **kwargs)
        axis.set_xlabel(labels[a])
        axis.set_ylabel(labels[b])
        axis.grid(True)
    axes[0].legend(fontsize=7.5, loc="lower right")
    figure.suptitle(f"Парето-фронты при seed {first_seed} и точный ориентир", fontsize=11)
    figure.savefig(out / "pareto.png")
    plt.close(figure)

    figure, axes = plt.subplots(1, 3, figsize=(10.4, 3.05), layout="constrained")
    xy = [(node["x"], -node["y"]) for node in problem.data["nodes"]]
    for axis, rep, name in zip(axes, reps.values(), ("Дешёвое", "Компромиссное", "Устойчивое")):
        for first, second in problem.data["edges"]:
            axis.plot([xy[first][0], xy[second][0]], [xy[first][1], xy[second][1]],
                      color="#c5d3e2", zorder=0)
        for index, (x, y) in enumerate(xy):
            if index in rep["sensor_nodes"]:
                color, ink, size = "#225184", "white", 340
            elif index in rep["uncovered_nodes"]:
                color, ink, size = "#efe3d5", "#543d25", 250
            else:
                color, ink, size = "#cbece4", "#153d38", 250
            axis.scatter(x, y, s=size, c=color, zorder=1)
            axis.text(x, y, str(index), color=ink, fontsize=8, ha="center", va="center")
        axis.set_title(name, fontsize=10, weight="bold")
        axis.set_aspect("equal")
        axis.set(xlim=(-0.55, 5.55), ylim=(-3.55, 0.55))
        axis.set_axis_off()
    figure.savefig(out / "placements.png")
    plt.close(figure)


def main():
    directory = Path(__file__).resolve().parent
    out, config = arguments(directory, __doc__)
    source = directory / config.get("data_file", "data/instance.json")
    problem = SensorProblem(json.loads(source.read_text(encoding="utf-8")), config["max_sensors"])
    exact = exact_front(problem)
    optimal_volume = hypervolume(exact, problem)
    runs, points, weights, summaries = [], [], [], []
    fronts = {"exact": exact}
    first_seed = config["seeds"][0]
    sample_fronts = {"exact": exact}

    for method in ("nsga2", "weighted"):
        by_method = {}
        for seed in config["seeds"]:
            start = perf_counter()
            if method == "nsga2":
                count, front = nsga_two(problem, config, seed)
                winners = {}
            else:
                count, front, winners = weighted_ga(problem, config, seed)
            elapsed = perf_counter() - start
            if seed == first_seed:
                sample_fronts[method] = front
            hits = len(front.keys() & exact.keys())
            runs.append({
                "method": method, "seed": seed, "evaluations": count,
                "front_size": len(front), "exact_hits": hits, "exact_recall": hits / len(exact),
                "exact_precision": hits / len(front), "hypervolume_ratio": hypervolume(front, problem) / optimal_volume,
                "min_cost": min(g[0] for g in front), "max_coverage": problem.n - min(g[1] for g in front),
                "max_worst_coverage": problem.n - min(g[2] for g in front), "seconds": elapsed,
            })
            for goal, mask in front.items():
                by_method[goal] = min(by_method.get(goal, mask), mask)
                points.append({"method": method, "seed": seed, **row_for(goal, mask, problem)})
            for (a, b, c), (mask, goal) in winners.items():
                weights.append({"seed": seed, "w_cost": a / config["weight_grid"],
                                "w_coverage": b / config["weight_grid"], "w_resilience": c / config["weight_grid"],
                                "on_exact_front": goal in exact, **row_for(goal, mask, problem)})

        fronts[method] = pareto_front(by_method)
        for metric in ("front_size", "exact_hits", "exact_recall", "exact_precision", "hypervolume_ratio",
                       "min_cost", "max_coverage", "max_worst_coverage", "seconds"):
            values = [row[metric] for row in runs if row["method"] == method]
            summaries.append({"method": method, "metric": metric, "n": len(values),
                              **statistics(values, lower_is_better=metric in {"min_cost", "seconds"})})

    reps = representative_solutions(fronts["nsga2"], problem)
    write_csv(out / "runs.csv", runs)
    write_csv(out / "summary.csv", summaries)
    write_csv(out / "per_run_fronts.csv", points)
    write_csv(out / "weighted_winners.csv", weights)
    for method, front in fronts.items():
        write_csv(out / f"front_{method}.csv", (row_for(goal, mask, problem) for goal, mask in front.items()))
    write_json(out / "representative_solutions.json", reps)
    write_json(out / "reference.json", {"front_size": len(exact), "hypervolume": optimal_volume,
                                       "reference": [problem.cost_limit + 1, problem.n + 1, problem.n + 1]})
    export_plots(out, sample_fronts, reps, problem, first_seed)


if __name__ == "__main__":
    main()
