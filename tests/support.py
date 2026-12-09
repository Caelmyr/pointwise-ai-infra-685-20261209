import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from texture_track.bench import Bench
from texture_track.ledger import Database


class Station(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'shift.sqlite'
        self.database = Database(self.path)
        self.bench = Bench(self.database)
        self.addCleanup(self.close)

    def close(self):
        self.database.close()

    def reopen(self):
        self.close()
        self.database = Database(self.path)
        self.bench = Bench(self.database)

    def do(self, op, **values):
        return self.bench.run({'op': op, **values})

    def stage(self, profile='part', readings=None, entry='case', fixture='tab', limit=100):
        use = self.profile(profile, readings)
        self.do('fixture', fixture=fixture, nominal=1)
        self.do('order', job=entry, profile=profile, fixtures=[fixture], checks=[self.card(limit=limit)])
        return use

    def profile(self, profile, readings=None):
        data = [['front', 1, [2, 0, -2, 0], [0, 0, 0, 0]]] if readings is None else readings
        return self.do('measure', profile=profile, readings=data)

    def install(self, job='case', fixture='tab', token='reading', reference=3, mark=0):
        return self.do('fit', job=job, fixture=fixture,
                       alignment={'token': token, 'reference': reference, 'mark': mark})

    @staticmethod
    def card(name='front-a', group='front', band=1, **other):
        return {'check': name, 'group': group, 'band': band, 'limit': 100, **other}

    def stock_and_issue(self):
        self.stage()
        self.install()
        return self.do('publish', job='case')

    def cli(self, requests):
        docs = requests if isinstance(requests, bytes) else b''.join(
            json.dumps(row).encode() + b'\n' for row in requests)
        return subprocess.run([sys.executable, '-B', '-m', 'texture_track','--archive',str(self.path)],
                              input=docs, capture_output=True, check=True, timeout=25)
