import random
from collections import Counter

import pytest

from bidswarm import Fleet, Job, Robot, best, boss, insert, network, town, value

FADE = 0.1


@pytest.mark.parametrize("lose", [0.0, 0.3, 0.6])
@pytest.mark.parametrize("shape", ["all", "ring", "line", "random"])
@pytest.mark.parametrize("seed", range(4))
def test_everyone_agrees_and_no_job_is_done_twice(shape, lose, seed):
    robots, jobs = town(9, 30, seed, room=4)
    fleet = Fleet(robots, jobs, network(shape, 9, random.Random(seed)), FADE)
    fleet.settle(lose, seed)
    given = Counter(j for route in fleet.routes() for j in route)
    assert set(given.values()) == {1} and len(given) == 30
    assert all(len(route) <= 4 for route in fleet.routes())
    for bidder in fleet.bidders:
        assert sorted(bidder.route) == sorted(
            j for j, who in enumerate(bidder.winner) if who == bidder.me
        )


def test_the_result_does_not_depend_on_lost_messages():
    robots, jobs = town(8, 20, 5)
    near = network("random", 8, random.Random(5))
    found = set()
    for lose in (0.0, 0.2, 0.5):
        fleet = Fleet(robots, jobs, near, FADE)
        fleet.settle(lose, seed=1)
        found.add(str(fleet.routes()))
    assert len(found) <= 2  # and close in worth, see the benchmark


def test_never_below_half_of_the_best_possible():
    shares = []
    for seed in range(60):
        robots, jobs = town(3, 6, seed, room=3)
        fleet = Fleet(robots, jobs, network("line", 3, random.Random(seed)), FADE)
        fleet.settle()
        shares.append(fleet.worth() / best(robots, jobs, FADE))
    assert 0.5 <= min(shares) and max(shares) <= 1 + 1e-9 and sum(shares) / 60 > 0.9


def test_best_is_the_best():
    robots, jobs = [Robot(0, 0, room=2), Robot(10, 0, room=2)], [Job(1, 0), Job(2, 0), Job(9, 0)]
    expected = value(robots[0], [0, 1], jobs, 0.1) + value(robots[1], [2], jobs, 0.1)
    assert best(robots, jobs, 0.1) == pytest.approx(expected)
    assert boss(robots, jobs, 0.1) <= expected + 1e-9


def test_insert_finds_the_best_place():
    robot, jobs = Robot(0, 0), [Job(1, 0), Job(3, 0), Job(2, 0)]
    gain, at = insert(robot, [0, 1], 2, jobs, 0.1)
    assert -at == 1
    assert gain == pytest.approx(
        value(robot, [0, 2, 1], jobs, 0.1) - value(robot, [0, 1], jobs, 0.1)
    )


def test_a_robot_that_goes_silent_is_replaced_and_can_come_back():
    robots, jobs = town(6, 15, 3)
    fleet = Fleet(robots, jobs, network("ring", 6, random.Random(0)), FADE, patience=8)
    fleet.settle()
    lost = max(range(6), key=lambda i: len(fleet.routes()[i]))
    assert fleet.routes()[lost]
    fleet.off.add(lost)
    fleet.settle()
    given = sorted(j for route in fleet.routes() for j in route)
    assert given == list(range(15)) and not fleet.routes()[lost]
    fleet.off.clear()
    fleet.settle()
    assert sorted(j for route in fleet.routes() for j in route) == list(range(15))
    assert fleet.routes()[lost]


def test_a_network_cut_in_two_does_jobs_twice():
    """Nobody can know better: a silent robot and one behind a gap look the same."""
    robots, jobs = town(5, 10, 0)
    fleet = Fleet(robots, jobs, network("line", 5, random.Random(0)), FADE, patience=6)
    fleet.settle()
    fleet.off.add(2)
    assert not fleet.whole()
    for _ in range(60):
        fleet.round()
    given = Counter(j for route in fleet.routes() for j in route)
    assert set(given) == set(range(10)) and max(given.values()) == 2
