from contextlib import contextmanager
import json
import sqlite3

from ..protocol import Invalid

SCHEMA = '''
CREATE TABLE IF NOT EXISTS stock (
    name TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    details TEXT NOT NULL,
    register TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fixture (
    name TEXT PRIMARY KEY,
    nominal INTEGER NOT NULL,
    available INTEGER NOT NULL CHECK (available IN (0, 1))
);
CREATE TABLE IF NOT EXISTS job (
    name TEXT PRIMARY KEY,
    stock TEXT NOT NULL,
    request TEXT NOT NULL,
    fixtures TEXT NOT NULL,
    fit TEXT,
    publication TEXT
);
CREATE TABLE IF NOT EXISTS used_witness (token TEXT PRIMARY KEY, job TEXT NOT NULL);
'''


def encode(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True)


def optional(value):
    return None if value is None else json.loads(value)


class Database:
    def __init__(self, path):
        self.connection = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.connection.executescript(SCHEMA)

    def close(self):
        self.connection.close()

    @contextmanager
    def write(self):
        self.connection.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise

    def profile(self, key):
        row = self.connection.execute('SELECT revision, details, register FROM stock WHERE name=?', (key,)).fetchone()
        if row is None:
            raise Invalid('unknown_profile')
        revision, details, register = row
        return {'profile': key, 'revision': revision, 'details': json.loads(details), 'register': json.loads(register)}

    def put_profile(self, key, details, register):
        self.connection.execute('INSERT INTO stock VALUES (?, 1, ?, ?) '
                                'ON CONFLICT(name) DO UPDATE SET revision=revision+1, '
                                'details=excluded.details, register=excluded.register', (key, encode(details), encode(register)))
        return self.connection.execute('SELECT revision FROM stock WHERE name=?', (key,)).fetchone()[0]

    def fixture(self, key):
        row = self.connection.execute('SELECT nominal, available FROM fixture WHERE name=?', (key,)).fetchone()
        if row is None:
            raise Invalid('unknown_fixture')
        delay, available = row
        return {'fixture': key, 'nominal': delay, 'available': bool(available)}

    def put_fixture(self, key, nominal, available):
        self.connection.execute('INSERT INTO fixture VALUES (?, ?, ?) '
                                'ON CONFLICT(name) DO UPDATE SET nominal=excluded.nominal, available=excluded.available',
                                (key, nominal, available))
        return self.fixture(key)

    def add_job(self, key, profile, request, choices):
        try:
            self.connection.execute('INSERT INTO job (name, stock, request, fixtures) VALUES (?, ?, ?, ?)',
                                    (key, profile, encode(request), encode(choices)))
        except sqlite3.IntegrityError:
            raise Invalid('duplicate_job') from None

    def order(self, key):
        row = self.connection.execute('SELECT stock, request, fixtures, fit, publication FROM job WHERE name=?', (key,)).fetchone()
        if row is None:
            raise Invalid('unknown_job')
        profile, specs, choices, fit, report = row
        return {'job': key, 'profile': profile, 'checks': json.loads(specs), 'fixtures': json.loads(choices),
                'fit': optional(fit), 'publication': optional(report)}

    def fit(self, key, reading, assembly):
        try:
            self.connection.execute('INSERT INTO used_witness VALUES (?, ?)', (reading, key))
        except sqlite3.IntegrityError:
            raise Invalid('witness_already_used') from None
        self.connection.execute('UPDATE job SET fit=? WHERE name=?', (encode(assembly), key))

    def publish(self, key, report):
        self.connection.execute('UPDATE job SET publication=? WHERE name=?', (encode(report), key))

    def dispatch_log(self):
        rows = self.connection.execute('SELECT name, stock, publication FROM job ORDER BY name')
        for key, profile, issued in rows:
            report = optional(issued)
            yield {'job': key, 'profile': profile, 'report': report}
