import argparse
import json
import sys

from .bench import Bench
from .ledger import Database
from .protocol import Invalid, decode


def replies(bench, source):
    for request, framing_error in decode(source):
        if framing_error:
            yield {'ok': False, 'error': framing_error}
            continue
        try:
            yield {'ok': True, **bench.run(request)}
        except Invalid as problem:
            yield {'ok': False, 'error': str(problem)}
        except KeyError:
            yield {'ok': False, 'error': 'missing_field'}


def main():
    arguments = argparse.ArgumentParser(description='Validate co-measured surface profiles from line-oriented input.')
    arguments.add_argument('--archive', required=True)
    parsed = arguments.parse_args()
    ledger = Database(parsed.archive)
    try:
        for answer in replies(Bench(ledger), sys.stdin.buffer):
            sys.stdout.write(json.dumps(answer, separators=(',', ':')) + '\n')
            sys.stdout.flush()
    finally:
        ledger.close()


if __name__ == '__main__':
    main()
