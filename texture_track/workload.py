import argparse
import json
import sys

from .protocol import FRAME_MAX


def rows(count):
    for index in range(count):
        scale = (index % 7) + 1
        weight = (index % 11) + 1
        if index % 2 == 0:
            profile = [scale, 0, -scale, 0]
            yield ['shoulder', weight, profile, profile.copy()]
        else:
            profile = [scale, -scale, scale, -scale]
            yield ['rim', weight, profile, [-height for height in profile]]


def normal(count):
    yield {'op': 'measure', 'profile': 'complete', 'readings': list(rows(count))}
    yield {'op': 'fixture', 'fixture': 'catalog-a', 'nominal': 0}
    yield {'op': 'fixture', 'fixture': 'catalog-b', 'nominal': 1}
    checks = [
        {'check': 'shoulder', 'group': 'shoulder', 'band': 1, 'limit': 600},
        {'check': 'rim', 'group': 'rim', 'band': 2, 'limit': 5000},
    ]
    yield {'op': 'order', 'job': 'complete', 'profile': 'complete', 'fixtures': ['catalog-a', 'catalog-b'],
           'checks': checks}
    yield {'op': 'preview', 'job': 'complete'}
    yield {'op': 'fit', 'job': 'complete', 'fixture': 'catalog-a',
           'alignment': {'token': 'complete-readback', 'reference': 3, 'mark': 3}}
    yield {'op': 'publish', 'job': 'complete'}
    yield {'op': 'receipt', 'job': 'complete'}
    yield {'op': 'audit_many', 'job': 'complete', 'requests': [
        {'check': 'shoulder', 'delay': 1, 'gain': '3/2'}, {'check': 'rim', 'delay': 2, 'gain': '1/2'},
    ]}


def write(stream, samples, full_frame=False):
    for index, item in enumerate(normal(samples)):
        data = json.dumps(item, separators=(',', ':')).encode()
        if index == 0 and full_frame:
            missing = FRAME_MAX - len(data)
            if missing < 0:
                raise ValueError('measurement cannot fit a legal frame')
            data = data + b' ' * missing
        stream.write(data + b'\n')


def main():
    arguments = argparse.ArgumentParser(description='Generate a deterministic cylinder screening session.')
    arguments.add_argument('--readings', type=int, default=50_000)
    arguments.add_argument('--max-frame', action='store_true')
    options = arguments.parse_args()
    if not 2 <= options.readings <= 50_000:
        arguments.error('--readings must be between 2 and 50,000')
    write(sys.stdout.buffer, options.readings, options.max_frame)


if __name__ == '__main__':
    main()
