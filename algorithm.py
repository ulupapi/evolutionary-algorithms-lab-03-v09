"""Модель датчиков, NSGA-II и базовый ГА со взвешенной суммой."""
from itertools import combinations
from random import Random

import numpy as np


def indices(mask):
    while mask:
        lowest = mask & -mask
        yield lowest.bit_length() - 1
        mask ^= lowest


class SensorProblem:
    def __init__(self, data, limit):
        self.data = data
        self.sites = data["sites"]
        self.n = len(data["nodes"])
        self.limit = limit
        self.length = len(self.sites)
        adjacency = [set() for _ in data["nodes"]]
        for a, b in data["edges"]:
            adjacency[a].add(b)
            adjacency[b].add(a)
        self.coverage = []
        for site in self.sites:
            ball = {site["node"]}
            for _ in range(site["radius"]):
                ball |= {v for u in ball for v in adjacency[u]}
            self.coverage.append(sum(1 << node for node in ball))
        self.costs = [site["cost"] for site in self.sites]
        self.cost_limit = sum(sorted(self.costs, reverse=True)[:self.limit])

    def objectives(self, mask):
        selected = list(indices(mask))
        united, duplicate = 0, 0
        for i in selected:
            duplicate |= united & self.coverage[i]
            united |= self.coverage[i]
        uncovered = self.n - united.bit_count()
        max_loss = max((self.coverage[i] & ~duplicate).bit_count() for i in selected)
        return sum(self.costs[i] for i in selected), uncovered, uncovered + max_loss

    def describe(self, mask):
        selected = list(indices(mask))
        union = 0
        for i in selected:
            union |= self.coverage[i]
        failures = []
        for failed in selected:
            remaining = 0
            for i in selected:
                if i != failed:
                    remaining |= self.coverage[i]
            failures.append({"failed_node": self.sites[failed]["node"],
                             "remaining_coverage": remaining.bit_count(),
                             "lost_nodes": list(indices(union & ~remaining))})
        cost, missing, missing_after_failure = self.objectives(mask)
        return {
            "mask": mask, "sensor_nodes": [self.sites[i]["node"] for i in selected],
            "cost": cost, "coverage": self.n - missing,
            "worst_coverage": self.n - missing_after_failure,
            "uncovered_nodes": [i for i in range(self.n) if not union & (1 << i)],
            "failure_cases": failures,
        }


def random_mask(problem, rng):
    count = rng.randint(1, problem.limit)
    return sum(1 << i for i in rng.sample(range(problem.length), count))


def variation(first, second, problem, config, rng):
    child = first
    if rng.random() < config["crossover_probability"]:
        take_first = rng.getrandbits(problem.length)
        child = (first & take_first) | (second & ~take_first)
    for i in range(problem.length):
        if rng.random() < config["mutation_probability"]:
            child ^= 1 << i
    count = child.bit_count()
    if count == 0:
        return 1 << rng.randrange(problem.length)
    if count > problem.limit:
        for i in rng.sample(list(indices(child)), count - problem.limit):
            child ^= 1 << i
    return child


def nondominated_sort(objectives):
    values = np.asarray(objectives, dtype=int)
    less_equal = np.all(values[:, None, :] <= values[None, :, :], axis=2)
    dominates = less_equal & ~less_equal.T
    dominated_by = dominates.sum(axis=0)
    current = np.flatnonzero(dominated_by == 0)
    fronts = []
    while current.size:
        fronts.append(current.tolist())
        dominated_by[current] = -1
        dominated_by -= dominates[current].sum(axis=0)
        current = np.flatnonzero(dominated_by == 0)
    return fronts


def crowding_distance(objectives, front):
    distances = dict.fromkeys(front, 0.0)
    if len(front) <= 2:
        return dict.fromkeys(front, float("inf"))
    for objective in range(len(objectives[0])):
        ordered = sorted(front, key=lambda index: objectives[index][objective])
        values = [objectives[index][objective] for index in ordered]
        width = values[-1] - values[0]
        if width == 0:
            continue
        distances[ordered[0]] = distances[ordered[-1]] = float("inf")
        for position in range(1, len(ordered) - 1):
            distances[ordered[position]] += (values[position + 1] - values[position - 1]) / width
    return distances


def ranks_and_distances(population):
    objectives = [entry[1] for entry in population]
    fronts = nondominated_sort(objectives)
    rank = [0] * len(population)
    crowding = [0.0] * len(population)
    for number, front in enumerate(fronts):
        for index, distance in crowding_distance(objectives, front).items():
            rank[index], crowding[index] = number, distance
    return rank, crowding, fronts


class Evaluations:
    def __init__(self, problem):
        self.problem = problem
        self.count = 0
        self.seen = {}

    def score(self, mask):
        self.count += 1
        objectives = self.problem.objectives(mask)
        self.seen[objectives] = min(self.seen.get(objectives, mask), mask)
        return mask, objectives


def nsga_two(problem, config, seed):
    rng = Random(seed)
    size = config["population"]
    evaluate = Evaluations(problem)
    population = [evaluate.score(random_mask(problem, rng)) for _ in range(size)]
    rank, crowding, _ = ranks_and_distances(population)

    def tournament():
        a, b = rng.randrange(size), rng.randrange(size)
        winner = min((a, b), key=lambda i: (rank[i], -crowding[i]))
        return population[winner][0]

    for _ in range(config["generations"]):
        children = [
            evaluate.score(variation(tournament(), tournament(), problem, config, rng))
            for _ in range(size)
        ]
        combined = population + children
        all_ranks, all_distances, fronts = ranks_and_distances(combined)
        selected = []
        for front in fronts:
            remaining = size - len(selected)
            if len(front) > remaining:
                selected.extend(sorted(front, key=lambda i: -all_distances[i])[:remaining])
                break
            selected.extend(front)
            if len(selected) == size:
                break
        population = [combined[i] for i in selected]
        rank = [all_ranks[i] for i in selected]
        crowding = [all_distances[i] for i in selected]

    return evaluate.count, pareto_front(evaluate.seen)


def weight_grid(divisions):
    for a in range(divisions + 1):
        for b in range(divisions + 1 - a):
            yield a, b, divisions - a - b


def weighted_ga(problem, config, seed):
    rng = Random(seed)
    size = config["weighted_population"]
    divisors = problem.cost_limit, problem.n, problem.n
    evaluate = Evaluations(problem)
    winners = {}
    for weights in weight_grid(config["weight_grid"]):
        def scalar_key(entry):
            mask, goals = entry
            scaled = tuple(value / scale for value, scale in zip(goals, divisors))
            return sum(w * v for w, v in zip(weights, scaled)), sum(scaled), mask

        def tournament():
            return min(rng.choice(population), rng.choice(population), key=scalar_key)[0]

        population = [evaluate.score(random_mask(problem, rng)) for _ in range(size)]
        for _ in range(config["weighted_generations"]):
            children = [
                evaluate.score(variation(tournament(), tournament(), problem, config, rng))
                for _ in range(size)
            ]
            population = sorted(population + children, key=scalar_key)[:size]
        mask, goals = min(population, key=scalar_key)
        winners[weights] = (mask, goals)
    return evaluate.count, pareto_front(evaluate.seen), winners


def pareto_front(entries):
    # В лексикографическом порядке доминатор может находиться только раньше.
    front = {}
    for goals in sorted(entries):
        if not any(previous[1] <= goals[1] and previous[2] <= goals[2] for previous in front):
            front[goals] = entries[goals]
    return front


def exact_front(problem):
    # Перебор измеряет качество, эволюционные методы его не используют.
    entries = {}
    for n in range(1, problem.limit + 1):
        for selected in combinations(range(problem.length), n):
            mask = sum(1 << i for i in selected)
            goals = problem.objectives(mask)
            entries[goals] = min(entries.get(goals, mask), mask)
    return pareto_front(entries)


def hypervolume(front, problem):
    """Доля объёма в нормирующем параллелепипеде, доминируемая фронтом."""
    ref_cost, ref_nodes = problem.cost_limit + 1, problem.n + 1
    min_cost = np.full((ref_nodes, ref_nodes), ref_cost)
    for cost, missing, missing_after_failure in front:
        column = min_cost[missing:, missing_after_failure:]
        np.minimum(column, cost, out=column)
    return float((ref_cost - min_cost).sum() / (ref_cost * ref_nodes**2))
