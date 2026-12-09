from collections import Counter

from ..signal import gain, thaw, threshold


def broken_joint_signatures(snapshot):
    inconsistent = []
    for group, bands in thaw(snapshot).items():
        for band, power in bands.items():
            if power.weight <= 0 or power.left < 0 or power.right < 0:
                inconsistent.append((group, band))
                continue
            if power.real is None and power.imag is None:
                continue
            if (power.real is None or power.imag is None or
                    power.real ** 2 + power.imag ** 2 > power.left * power.right):
                inconsistent.append((group, band))
    return inconsistent


def compare_receipt(job):
    placement, publication = job['fit'], job['publication']
    if publication is None:
        return {'state': 'open', 'errors': [], 'entry_counts': {}}
    if placement is None:
        return {'state': 'inconsistent', 'errors': ['missing_installation'], 'entry_counts': {}}
    errors = []
    if publication['job'] != job['job'] or publication['profile'] != job['profile']:
        errors.append('incorrect_publication_key')
    installed = {key: value for key, value in placement.items() if key != 'snapshot'}
    if publication['fit'] != installed:
        errors.append('incorrect_published_fit')
    original_checks = {entry['check']: entry for entry in job['checks']}
    received = publication['checks']
    if [check['check'] for check in received] != list(original_checks):
        errors.append('different_checks')
    bad_joint = broken_joint_signatures(placement['snapshot'])
    if bad_joint:
        errors.append('impossible_joint_signature')
    if not errors:
        powers = thaw(placement['snapshot'])
        for entry in received:
            before = original_checks[entry['check']]
            if any(entry[field] != before[field] for field in ('group', 'band', 'limit', 'gain')):
                errors.append('changed_check')
                continue
            current = powers[before['group']][str(before['band'])]
            calculated = current.judging_power(before['band'], placement['delay'], gain(before['gain']))
            if calculated is None:
                continue
            expected = 'eligible' if calculated <= threshold(before['limit']) else 'held'
            if (entry['power'], entry['status'], entry['weight'], entry['delay']) != (
                    str(calculated), expected, current.weight, placement['delay']):
                errors.append('inconsistent_published_reading')
    counts = Counter(item['status'] for item in received)
    return {'state': 'consistent' if not errors else 'inconsistent',
            'errors': sorted(set(errors)), 'entry_counts': dict(counts)}
