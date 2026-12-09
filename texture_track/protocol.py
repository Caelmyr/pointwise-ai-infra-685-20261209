import json
import re


class Invalid(ValueError):
    """A workshop request failed validation."""


NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z')
FRAME_MAX = 4_194_304


def name(value, reason):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise Invalid(reason)
    return value


def integer(value, low, high, reason):
    if type(value) is not int or not low <= value <= high:
        raise Invalid(reason)
    return value


def invalid_json(_):
    raise Invalid('invalid_json')


def decode(stream):
    while row := stream.readline(FRAME_MAX + 2):
        if len(row) <= FRAME_MAX or len(row) == FRAME_MAX + 1 and row.endswith(b'\n'):
            try:
                yield json.loads(row.decode('utf-8'), parse_constant=invalid_json), None
            except (ValueError, UnicodeError, RecursionError):
                yield None, 'invalid_json'
            continue
        while row and not row.endswith(b'\n'):
            row = stream.readline(65536)
        yield None, 'oversize'
