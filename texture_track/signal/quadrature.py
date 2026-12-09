from dataclasses import dataclass

from ..protocol import Invalid, integer, name

MAX_READINGS = 50_000
MAX_WEIGHT = 1_000_000
MAX_TICK = 10_000_000


def samples(values):
    if not isinstance(values, list) or len(values) != 4:
        raise Invalid('invalid_four_phase_reading')
    return tuple(integer(value, -MAX_TICK, MAX_TICK, 'invalid_height') for value in values)


def turn(real, imag, quarters):
    angles = ((real, imag), (-imag, real), (-real, -imag), (imag, -real))
    return angles[quarters % 4]


def amplitude(values, band):
    first, second, third, fourth = values
    if band == 1:
        return first - third, fourth - second
    return first - second + third - fourth, 0


@dataclass(frozen=True)
class Pair:
    group: str
    weight: int
    a: tuple
    b: tuple

    @classmethod
    def parse(cls, row):
        if not isinstance(row, list) or len(row) != 4:
            raise Invalid('invalid_pair')
        group, weight, a, b = row
        return cls(name(group, 'invalid_group'), integer(weight, 1, MAX_WEIGHT, 'invalid_weight'), samples(a), samples(b))

    def as_json(self):
        return [self.group, self.weight, list(self.a), list(self.b)]

    def mode(self, band):
        ax, ay = amplitude(self.a, band)
        bx, by = amplitude(self.b, band)
        return ax * ax + ay * ay, bx * bx + by * by, ax * bx + ay * by, ay * bx - ax * by


def pairs(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_READINGS:
        raise Invalid('invalid_readings')
    return [Pair.parse(row) for row in rows]
