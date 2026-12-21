"""How good the shared result is, and how long it takes. Writes results.json."""

import json
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import mean

from bidswarm import Fleet, best, boss, nearest, network, town

FADE = 0.1  # a job loses about 10% of its worth per minute


def small(seed):
    robots, jobs = town(3, 7, seed, room=3)
    fleet = Fleet(robots, jobs, network("line", 3, random.Random(seed)), FADE)
    fleet.settle()
    top = best(robots, jobs, FADE)
    return fleet.worth() / top, boss(robots, jobs, FADE) / top, nearest(robots, jobs, FADE) / top


def large(case):
    shape, lose, seed = case
    robots, jobs = town(20, 60, seed)
    fleet = Fleet(robots, jobs, network(shape, 20, random.Random(seed)), FADE)
    rounds = fleet.settle(lose, seed)
    return rounds, fleet.worth() / boss(robots, jobs, FADE)


def failure(seed):
    """Three of 20 robots fall silent. If that cuts the network in two, both parts take over the jobs
    of the other, so some jobs are done twice."""
    robots, jobs = town(20, 60, seed)
    fleet = Fleet(robots, jobs, network("random", 20, random.Random(seed)), FADE, patience=15)
    fleet.settle()
    fleet.off = set(random.Random(seed).sample(range(20), 3))
    lost = 60 - sum(map(len, fleet.routes()))
    if fleet.whole():
        rounds = fleet.settle()
    else:
        rounds = None
        for _ in range(200):
            fleet.round()
    given = [j for route in fleet.routes() for j in route]
    return rounds, lost, 60 - len(set(given)), len(given) - len(set(given))


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(small, range(300), chunksize=10))
        results = {
            "small": {name: {"mean": round(mean(r[i] for r in rows), 4), "worst": round(min(r[i] for r in rows), 4)}
                      for i, name in enumerate(("bidding", "boss", "nearest"))}
        }  # fmt: skip
        print(results["small"])
        results["large"] = []
        for shape, lose in product(("all", "random", "ring", "line"), (0.0, 0.3, 0.6)):
            rows = list(pool.map(large, [(shape, lose, seed) for seed in range(10)]))
            results["large"].append({"network": shape, "lost": lose, "rounds": round(mean(r[0] for r in rows), 1), "share_of_boss": round(mean(r[1] for r in rows), 4)})  # fmt: skip
            print(results["large"][-1])
        rows = list(pool.map(failure, range(40)))
        for name, part in (
            ("whole", [r for r in rows if r[0]]),
            ("cut_in_two", [r for r in rows if not r[0]]),
        ):
            results[f"three_of_20_silent_{name}"] = {
                "cases": len(part),
                "rounds": round(mean(r[0] or 0 for r in part), 1),
                "jobs_lost": round(mean(r[1] for r in part), 1),
                "jobs_left_undone": round(mean(r[2] for r in part), 2),
                "jobs_done_twice": round(mean(r[3] for r in part), 1),
            }
            print(name, results[f"three_of_20_silent_{name}"])
    with open("results.json", "w") as file:
        json.dump(results, file, indent=2)
