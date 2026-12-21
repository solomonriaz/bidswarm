"""Delivery robots that share out their jobs by bidding, without a boss.

Every robot knows all jobs and can talk only to the robots around it. Each one picks the jobs that
suit it best and names a price: how much the job adds to its own route. The highest price wins. News
of the prices travels from neighbour to neighbour, so for a while two robots may believe that they
have won the same job. The rules for settling this come from the consensus-based bundle algorithm by
Choi, Brunet and How (2009).
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Sequence
from itertools import permutations
from typing import NamedTuple


class Job(NamedTuple):
    x: float
    y: float
    worth: float = 1.0


class Robot(NamedTuple):
    x: float
    y: float
    speed: float = 1.0
    room: int = 5  # jobs it can take at once


class News(NamedTuple):
    sender: int
    bids: list[float]
    winner: list[int | None]
    heard: list[int]


def value(robot: Robot, route: Iterable[int], jobs: Sequence[Job], fade: float) -> float:
    """What a route is worth. A job loses value while its customer waits, by a share of `fade` per
    unit of time."""
    total, time, x, y = 0.0, 0.0, robot.x, robot.y
    for number in route:
        job = jobs[number]
        time += math.hypot(job.x - x, job.y - y) / robot.speed
        total += job.worth * math.exp(-fade * time)
        x, y = job.x, job.y
    return total


def insert(robot: Robot, route: list[int], job: int, jobs: Sequence[Job], fade: float) -> tuple[float, int]:  # fmt: skip
    """The best place for one more job on the route, and what it adds there."""
    before = value(robot, route, jobs, fade)
    return max(
        (value(robot, [*route[:at], job, *route[at:]], jobs, fade) - before, -at)
        for at in range(len(route) + 1)
    )


def beats(bid: float, who: int | None, other: float, other_who: int | None) -> bool:
    """The higher bid wins, and of two equal ones the robot with the lower number."""
    if who is None or other_who is None:
        return who is not None
    return (bid, -who) > (other, -other_who)


class Bidder:
    def __init__(self, me: int, robots: Sequence[Robot], jobs: Sequence[Job], fade: float, patience: float = math.inf) -> None:  # fmt: skip
        self.me, self.robot, self.jobs, self.fade, self.patience = (
            me,
            robots[me],
            jobs,
            fade,
            patience,
        )
        self.bundle: list[int] = []  # jobs in the order they were won
        self.route: list[int] = []  # the same jobs in the order of the visits
        self.bids = [0.0] * len(jobs)
        self.winner: list[int | None] = [None] * len(jobs)
        self.heard = [0] * len(robots)  # the round of the latest news from every robot

    def build(self) -> None:
        """Adds jobs that this robot can win, the best first."""
        while len(self.bundle) < self.robot.room:
            # A later job may not get a higher bid than an earlier one. Without this rule, robots
            # can outbid each other in circles forever (Johnson et al., 2012).
            ceiling = min((self.bids[j] for j in self.bundle), default=math.inf)
            best = None
            for j in range(len(self.jobs)):
                if j in self.bundle:
                    continue
                gain, at = insert(self.robot, self.route, j, self.jobs, self.fade)
                bid = min(gain, ceiling)
                if beats(bid, self.me, self.bids[j], self.winner[j]) and (best is None or gain > best[0]):  # fmt: skip
                    best = (gain, j, -at, bid)
            if best is None:
                return
            _, j, at, bid = best
            self.bundle.append(j)
            self.route.insert(at, j)
            self.bids[j], self.winner[j] = bid, self.me

    def news(self, now: int) -> News:
        self.heard[self.me] = now
        return News(self.me, self.bids[:], self.winner[:], self.heard[:])

    def hear(self, messages: Iterable[News], now: int) -> None:
        self.heard[self.me] = now
        for message in messages:
            for j in range(len(self.jobs)):
                self._settle(j, message)
            for who, when in enumerate(message.heard):
                self.heard[who] = max(self.heard[who], when)
        for j, who in enumerate(self.winner):
            if who is not None and now - self.heard[who] > self.patience:
                self.bids[j], self.winner[j] = 0.0, None  # nobody has heard from the winner lately
        for number, j in enumerate(self.bundle):
            if self.winner[j] != self.me:
                # The bids for later jobs assumed that this one is on the route.
                for later in self.bundle[number + 1 :]:
                    if self.winner[later] == self.me:
                        self.bids[later], self.winner[later] = 0.0, None
                self.bundle = self.bundle[:number]
                self.route = [k for k in self.route if k in self.bundle]
                break

    def _settle(self, j: int, message: News) -> None:
        """Whom to believe about job j. News about a robot counts more if it is fresher, and what a
        robot says about itself is the freshest."""
        me, them, mine, theirs = self.me, message.sender, self.winner[j], message.winner[j]
        higher = beats(message.bids[j], theirs, self.bids[j], mine)

        def fresher(who: int) -> bool:
            return message.heard[who] > self.heard[who]

        take = clear = False
        if theirs == them:
            take = mine in (them, None) or higher or (mine != me and fresher(mine))
        elif theirs == me:
            clear = mine == them or (mine not in (me, None) and fresher(mine))
        elif theirs is None:
            take = mine == them or (mine not in (me, None) and fresher(mine))
        elif mine == me:
            take = fresher(theirs) and higher
        elif mine == them:
            take = fresher(theirs)
            clear = not take
        elif mine in (theirs, None):
            take = fresher(theirs)
        else:
            take = fresher(theirs) and (fresher(mine) or higher)
            clear = not take and fresher(mine) and self.heard[theirs] > message.heard[theirs]
        if take:
            self.bids[j], self.winner[j] = message.bids[j], theirs
        elif clear:
            self.bids[j], self.winner[j] = 0.0, None


class Fleet:
    """Runs all robots in rounds. In a round everyone hears their neighbours and then thinks."""

    def __init__(self, robots: Sequence[Robot], jobs: Sequence[Job], near: Sequence[Iterable[int]], fade: float, patience: float = math.inf) -> None:  # fmt: skip
        self.near, self.now, self.off = near, 0, set()
        self.robots, self.jobs, self.fade = robots, jobs, fade
        self.bidders = [Bidder(i, robots, jobs, fade, patience) for i in range(len(robots))]
        for bidder in self.bidders:
            bidder.build()

    def round(self, lose: float = 0.0, rng: random.Random | None = None) -> None:
        self.now += 1
        news = {b.me: b.news(self.now) for b in self.bidders if b.me not in self.off}
        for me in news:
            heard = [
                news[k] for k in self.near[me] if k in news and not (lose and rng.random() < lose)
            ]
            self.bidders[me].hear(heard, self.now)
            self.bidders[me].build()

    def whole(self) -> bool:
        """Can news still get from every robot that is switched on to every other one?"""
        on = {b.me for b in self.bidders} - self.off
        reached, stack = set(), [min(on)]
        while stack:
            me = stack.pop()
            if me not in reached:
                reached.add(me)
                stack.extend(on.intersection(self.near[me]))
        return reached == on

    def agreed(self) -> bool:
        """Do all robots that are switched on believe the same, and is it true?"""
        on = [b for b in self.bidders if b.me not in self.off]
        same = all(b.winner == on[0].winner for b in on)
        return same and all((on[0].winner[j] == b.me) == (j in b.bundle) for b in on for j in range(len(self.jobs)))  # fmt: skip

    def settle(self, lose: float = 0.0, seed: int = 0, limit: int = 2000) -> int:
        """Rounds until everyone agrees for good. `for good` means as many quiet rounds as it takes
        news to cross the network a few times."""
        rng, first, quiet = random.Random(seed), self.now, 0
        while quiet < 3 * len(self.robots):
            if self.now - first > limit:
                raise RuntimeError("no agreement")
            before = [b.winner[:] for b in self.bidders]
            self.round(lose, rng)
            calm = self.agreed() and before == [b.winner for b in self.bidders]
            quiet = quiet + 1 if calm else 0
        return self.now - first - quiet

    def routes(self) -> list[list[int]]:
        return [[] if b.me in self.off else b.route for b in self.bidders]

    def worth(self) -> float:
        return sum(
            value(r, route, self.jobs, self.fade) for r, route in zip(self.robots, self.routes())
        )


def boss(robots: Sequence[Robot], jobs: Sequence[Job], fade: float) -> float:
    """One computer that knows everything and always hands out the most valuable job next."""
    routes: list[list[int]] = [[] for _ in robots]
    left = set(range(len(jobs)))
    while left:
        options = [(*insert(r, routes[i], j, jobs, fade), i, j) for i, r in enumerate(robots) if len(routes[i]) < r.room for j in left]  # fmt: skip
        if not options:
            break
        _, at, i, j = max(options)
        routes[i].insert(-at, j)
        left.remove(j)
    return sum(value(r, route, jobs, fade) for r, route in zip(robots, routes))


def nearest(robots: Sequence[Robot], jobs: Sequence[Job], fade: float) -> float:
    """Every job in turn goes to the robot that is closest to it and has room."""
    routes: list[list[int]] = [[] for _ in robots]
    for j, job in enumerate(jobs):
        free = [i for i, r in enumerate(robots) if len(routes[i]) < r.room]
        if free:
            i = min(free, key=lambda i: math.hypot(robots[i].x - job.x, robots[i].y - job.y))
            routes[i].append(j)
    return sum(value(r, route, jobs, fade) for r, route in zip(robots, routes))


def best(robots: Sequence[Robot], jobs: Sequence[Job], fade: float) -> float:
    """The best possible result, by trying everything. For small cases only."""
    reachable = {0: 0.0}  # set of jobs already given away, as bits -> best worth
    for robot in robots:
        routes: dict[int, float] = {}
        for size in range(robot.room + 1):
            for route in permutations(range(len(jobs)), size):
                bits = sum(1 << j for j in route)
                routes[bits] = max(routes.get(bits, 0.0), value(robot, route, jobs, fade))
        after: dict[int, float] = {}
        for taken, worth in reachable.items():
            for bits, more in routes.items():
                if not taken & bits:
                    after[taken | bits] = max(after.get(taken | bits, 0.0), worth + more)
        reachable = after
    return max(reachable.values())


def network(shape: str, count: int, rng: random.Random) -> list[list[int]]:
    """Who can talk to whom: all, ring, line, or a random network with few links."""
    near: list[set[int]] = [set() for _ in range(count)]

    def connect(a: int, b: int) -> None:
        if a != b:
            near[a].add(b)
            near[b].add(a)

    for i in range(1, count):
        connect(i, {"line": i - 1, "ring": i - 1}.get(shape, rng.randrange(i)))
        if shape == "all":
            for j in range(i):
                connect(i, j)
    if shape == "ring":
        connect(0, count - 1)
    if shape == "random":
        for _ in range(count // 2):
            connect(rng.randrange(count), rng.randrange(count))
    return [sorted(x) for x in near]


def town(robots: int, jobs: int, seed: int, room: int = 5) -> tuple[list[Robot], list[Job]]:
    """Robots and customers at random places in a square of 1 by 1 km. Times are in minutes."""
    rng = random.Random(seed)
    place = lambda: (rng.uniform(0, 1000), rng.uniform(0, 1000))
    return [Robot(*place(), rng.uniform(80, 160), room) for _ in range(robots)], [Job(*place(), rng.uniform(1, 3)) for _ in range(jobs)]  # fmt: skip
