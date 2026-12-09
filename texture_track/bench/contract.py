from dataclasses import dataclass

from ..protocol import Invalid, integer, name
from ..signal import gain, quarter, threshold

MAX_CHECKS = 96
MAX_FIXTURES = 32


@dataclass(frozen=True)
class Check:
    name: str
    group: str
    band: int
    limit: object
    gain: object

    @classmethod
    def parse(cls, entry):
        if not isinstance(entry, dict):
            raise Invalid('invalid_check')
        return cls(name(entry['check'], 'invalid_check'), name(entry['group'], 'invalid_group'),
                   integer(entry['band'], 1, 2, 'invalid_band'), threshold(entry['limit']), gain(entry.get('gain', 1)))

    def as_json(self):
        return {'check': self.name, 'group': self.group, 'band': self.band,
                'limit': str(self.limit), 'gain': str(self.gain)}

    def select(self, profile):
        if self.group not in profile:
            raise Invalid('group_not_measured')
        return profile[self.group][str(self.band)]

    def calculate(self, profile, delay, multiplier=None):
        effective = self.gain if multiplier is None else multiplier
        selected = self.select(profile)
        calculated = selected.judging_power(self.band, delay, effective)
        return {**self.as_json(), 'delay': delay, 'gain': str(effective), 'weight': selected.weight,
                'power': None if calculated is None else str(calculated),
                'status': 'pending' if calculated is None else ('eligible' if calculated <= self.limit else 'held')}


def checks(values):
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_CHECKS:
        raise Invalid('invalid_checks')
    result = [Check.parse(spec) for spec in values]
    if len({spec.name for spec in result}) != len(result):
        raise Invalid('duplicate_check')
    return result


def fixtures(values):
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_FIXTURES:
        raise Invalid('invalid_fixtures')
    result = [name(value, 'invalid_fixture') for value in values]
    if len(set(result)) != len(result):
        raise Invalid('duplicate_fixture')
    return result


@dataclass(frozen=True)
class Alignment:
    token: str
    start: int
    end: int

    @classmethod
    def parse(cls, entry):
        if not isinstance(entry, dict):
            raise Invalid('invalid_alignment_reading')
        return cls(name(entry['token'], 'invalid_witness'), quarter(entry['reference']), quarter(entry['mark']))

    @property
    def observed(self):
        return (self.end - self.start) % 4

    def as_json(self):
        return {'token': self.token, 'reference': self.start, 'mark': self.end}
