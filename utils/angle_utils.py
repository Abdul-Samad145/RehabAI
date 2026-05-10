from __future__ import annotations

import math
from typing import Iterable, Tuple

Point = Tuple[float, float]


def calculate_angle(a: Iterable[float], b: Iterable[float], c: Iterable[float]) -> float:
    """Return the angle ABC in degrees for 2D or 3D landmark coordinates."""
    ax, ay, *arest = list(a)
    bx, by, *brest = list(b)
    cx, cy, *crest = list(c)

    az = arest[0] if arest else 0.0
    bz = brest[0] if brest else 0.0
    cz = crest[0] if crest else 0.0

    ba = (ax - bx, ay - by, az - bz)
    bc = (cx - bx, cy - by, cz - bz)

    dot = sum(x * y for x, y in zip(ba, bc))
    norm_ba = math.sqrt(sum(x * x for x in ba))
    norm_bc = math.sqrt(sum(x * x for x in bc))

    if norm_ba == 0 or norm_bc == 0:
        return 0.0

    cosine = max(-1.0, min(1.0, dot / (norm_ba * norm_bc)))
    return math.degrees(math.acos(cosine))


def midpoint(a: Point, b: Point) -> Point:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def vertical_alignment_score(top: Point, bottom: Point, tolerance: float = 0.08) -> float:
    offset = abs(top[0] - bottom[0])
    return max(0.0, 100.0 * (1.0 - offset / tolerance))
