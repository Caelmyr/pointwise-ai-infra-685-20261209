from dataclasses import dataclass
from fractions import Fraction
import re

from ..protocol import Invalid, integer
from .quadrature import turn

MAX_GROUPS = 128
MAX_RATIONAL = 10**24
RATIONAL = re.compile(r'[0-9]{1,42}(?:/[0-9]{1,13}|\.[0-9]{1,12})?\Z')


def number(value, ceiling, category):
    if type(value) is int:
        result = Fraction(value)
    elif isinstance(value, str) and RATIONAL.fullmatch(value):
        try:
            result = Fraction(value)
        except ZeroDivisionError:
            raise Invalid(category) from None
    else:
        raise Invalid(category)
    if not 0 <= result <= ceiling:
        raise Invalid(category)
    return result


def gain(value):
    return number(value, 64, 'invalid_gain')


def threshold(value):
    return number(value, MAX_RATIONAL, 'invalid_threshold')


def quarter(value):
    return integer(value, 0, 3, 'invalid_phase')


@dataclass(frozen=True)
class BandPower:
    weight: int
    left: int
    right: int
    real: int | None
    imag: int | None

    @classmethod
    def read(cls, row):
        return cls(row['weight'], row['left'], row['right'], row.get('real'), row.get('imag'))

    def as_json(self, joint):
        value = {'weight': self.weight, 'left': self.left, 'right': self.right}
        if joint:
            value.update(real=self.real, imag=self.imag)
        return value

    def marginal(self, multiplier):
        return (self.left + self.right * multiplier * multiplier) / self.weight

    def cross(self, band, delay):
        if self.real is None or self.imag is None:
            return None
        return turn(self.real, self.imag, -band * delay)[0]

    def judging_power(self, band, delay, multiplier):
        """Exact weighted mean squared distance from A to adjusted B.

        For every pair the adjusted probe is ``gain * R(band*delay) B`` with
        the declared quarter-turn order.  The accumulated integer moments are
        total weight W, probe energies L/R and the joint cross C = A conj(B);
        rotating B by k quarters makes the cross real part equal to
        ``cross(band, delay)``.  The grade is therefore the exact rational

            (L + gain**2 * R - 2 * gain * cross) / W

        with no rounding before the limit comparison.  A marginal-only archive
        saved only the two probe energies and cannot recover the phase term;
        such a reading is unverifiable (``None`` -> pending) unless gain is
        zero, which darkens B completely so L/W still resolves it.
        """
        if self.real is None or self.imag is None:
            if multiplier == 0:
                return Fraction(self.left, self.weight)
            return None
        cross = self.cross(band, delay)
        total = Fraction(self.left) + multiplier * multiplier * self.right - 2 * multiplier * cross
        return total / self.weight


def reduce(records):
    data = {}
    for entry in records:
        if entry.group not in data:
            if len(data) >= MAX_GROUPS:
                raise Invalid('too_many_groups')
            data[entry.group] = {1: [0, 0, 0, 0, 0], 2: [0, 0, 0, 0, 0]}
        for band, sums in data[entry.group].items():
            weights = (1, *entry.mode(band))
            for index, value in enumerate(weights):
                sums[index] += value * entry.weight
    return {key: {str(band): BandPower(*sums) for band, sums in bands.items()}
            for key, bands in sorted(data.items())}


def thaw(entries):
    return {key: {band: BandPower.read(record) for band, record in bands.items()}
            for key, bands in entries.items()}


def freeze(entries, joint):
    return {key: {band: record.as_json(joint) for band, record in bands.items()}
            for key, bands in entries.items()}
