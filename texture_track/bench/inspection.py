from ..protocol import Invalid, name
from ..signal import gain, quarter, thaw
from .contract import checks

MAX_REQUESTS = 128


def prior_view(job, requested):
    if not isinstance(requested, list) or not 1 <= len(requested) <= MAX_REQUESTS:
        raise Invalid('invalid_audit_requests')
    products = {spec.name: spec for spec in checks(job['checks'])}
    measurements = thaw(job['fit']['snapshot'])
    results = []
    seen = set()
    for entry in requested:
        if not isinstance(entry, dict):
            raise Invalid('invalid_audit_request')
        key = name(entry['check'], 'invalid_check')
        spec = products.get(key)
        if spec is None:
            raise Invalid('unknown_check')
        current = quarter(entry['delay'])
        multiplier = gain(entry['gain']) if 'gain' in entry else spec.gain
        identity = (key, current, multiplier)
        if identity in seen:
            raise Invalid('duplicate_audit_request')
        seen.add(identity)
        results.append(spec.calculate(measurements, current, multiplier))
    fit = job['fit']
    return {'job': job['job'], 'fixture': fit['fixture'], 'revision': fit['revision'], 'results': results}


def read_item(job, data):
    part = {'check': data['check'], 'delay': data['delay']}
    if 'gain' in data:
        part['gain'] = data['gain']
    result = prior_view(job, [part])
    fields, = result.pop('results')
    return {**result, **fields}
