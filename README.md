# bidswarm

[![tests](https://github.com/solomonriaz/bidswarm/actions/workflows/tests.yml/badge.svg)](https://github.com/solomonriaz/bidswarm/actions/workflows/tests.yml)

Delivery robots that share out their jobs without a boss. Each robot bids for the jobs that suit it and talks only to the robots around it. After a while everyone agrees who does what. In 300 small cases where I could try every possible plan, the robots reached 98.4% of the best one. That is exactly as good as a central computer that always hands out the most valuable job next.

```python
from bidswarm import Fleet, Job, Robot

robots = [Robot(0, 0, room=2), Robot(10, 0, room=2)]
jobs = [Job(1, 0), Job(2, 0), Job(9, 0)]
fleet = Fleet(robots, jobs, near=[[1], [0]], fade=0.1)
fleet.settle()
print(fleet.routes())  # [[0, 1], [2]]
```

## Inspired by Anduril

In [Anduril's Lattice](https://developer.anduril.com/guides/tasks/overview), a service called Task Manager keeps all tasks and sends each one to its agent. I like how clearly the documentation describes the life of a task. It made me curious about the opposite case: what if there is no place that everyone can reach, and the robots have to sort it out themselves? The robots here deliver parcels.

This is an independent project. It is not affiliated with Anduril and uses nothing of theirs.

## How it works

The method is the [consensus-based bundle algorithm](https://doi.org/10.1109/TRO.2009.2022423) by Choi, Brunet and How (2009).

1. Every robot adds jobs to its route, the best first. Its bid is what the job adds to the worth of the route. A parcel is worth less the longer its customer waits.
2. It tells its neighbours the highest bid it knows for every job, and who made it.
3. When two robots disagree, a table of rules decides whom to believe. Fresher news counts more, and a robot knows best about itself.
4. A robot that loses a job also gives back all jobs it took after that one, because their bids assumed the longer route. Then it bids again.

The robots stop when nothing changes any more. A robot that has not been heard of for some time loses its jobs, and the others take over.

## Results

From `results.json`, written by `python benchmark.py`.

**Quality.** 3 robots and 7 jobs, 300 cases, compared with the best of all plans.

| | Mean | Worst case |
|---|---|---|
| bidding | **98.4%** | 88.8% |
| central computer, best job next | **98.4%** | 88.8% |
| each job to the nearest robot | 84.9% | 53.0% |

**Rounds until everyone agrees.** 20 robots and 60 jobs, mean of 10 cases. The plans were within 0.2% of the central computer in every row.

| Who hears whom | No messages lost | 30% lost | 60% lost |
|---|---|---|---|
| everyone | 6 | 9 | 12 |
| random network | 23 | 29 | 47 |
| ring | 44 | 59 | 101 |
| line | 61 | 81 | 152 |

Lost messages cost time and no quality.

**Three of 20 robots fall silent.** In 15 of 40 cases the others could still reach each other. They took over all 9 jobs after 27 rounds on average. In the other 25 cases the network was cut into parts that could not hear each other. Each part then did the jobs of the other as well, and 13 of 60 jobs were done twice. The robots cannot know better, since a broken robot and one behind a hill look the same from far away.

## Run it

```
git clone https://github.com/solomonriaz/bidswarm
cd bidswarm
pip install -e ".[dev]"
pytest
python benchmark.py
```

## Limitations

- All robots know all jobs from the start.
- The robots agree first and drive later. New jobs on the way would need new bids.
- The paper proves that the result is at least half as good as the best one if jobs only get less valuable as a route grows. With my values that is not always true, so I use the fix by Johnson and others (2012), where a later bid is never higher than an earlier one.

## License

MIT, for the code in this repository.
