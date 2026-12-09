from collections import Counter

from ..protocol import Invalid


def report_fields(post):
    return {'job': post['job'], 'profile': post['profile'], 'fitted': post['fit'] is not None,
            'publication': post['publication']}


def published(post):
    report = post['publication']
    if report is None:
        raise Invalid('not_published')
    return report


def summary_book(database):
    result = []
    for row in database.dispatch_log():
        report = row['report']
        if report is None:
            result.append({'job': row['job'], 'profile': row['profile'], 'published': False})
            continue
        groups = Counter(item['status'] for item in report['checks'])
        result.append({'job': row['job'], 'profile': row['profile'], 'published': True,
                       'fixture': report['fit']['fixture'], 'revision': report['fit']['revision'],
                       'counts': dict(groups)})
    return result


def inspect_joint(register):
    frozen = []
    for group, bands in register.items():
        frequencies = []
        for band, item in bands.items():
            self_consistent = item['left'] >= 0 and item['right'] >= 0 and item['weight'] > 0
            stored = 'real' in item and 'imag' in item
            if stored and self_consistent:
                length = item['real'] ** 2 + item['imag'] ** 2
                self_consistent = length <= item['left'] * item['right']
            frequencies.append({'band': int(band), 'weight': item['weight'],
                                'evidence': 'joint' if stored else 'marginal', 'consistent': self_consistent})
        frozen.append({'group': group, 'frequencies': frequencies})
    return frozen


def audit_book(post):
    fit = post['fit']
    if fit is None:
        return {'job': post['job'], 'fitted': False, 'status': 'awaiting_fit', 'bands': []}
    rows = inspect_joint(fit['snapshot'])
    frequencies = [band for row in rows for band in row['frequencies']]
    valid = all(band['consistent'] for band in frequencies)
    joint = all(band['evidence'] == 'joint' for band in frequencies)
    marginal = all(band['evidence'] == 'marginal' for band in frequencies)
    mark = fit['witness']
    seen_shift = (mark['mark'] - mark['reference']) % 4
    # New mountings record the witnessed alignment as the release delay and
    # keep the card's nominal preview phase separately.  First-generation
    # archives only stored the nominal as delay and a marginal snapshot.
    actual_phase = fit.get('delay', seen_shift)
    nominal_phase = fit.get('nominal', actual_phase)
    return {'job': post['job'], 'fitted': True, 'status': 'consistent' if valid else 'inconsistent',
            'evidence': 'joint' if joint else ('marginal' if marginal else 'mixed'),
            'observed_phase': seen_shift, 'actual_phase': actual_phase,
            'nominal_phase': nominal_phase, 'signed_phase': actual_phase, 'bands': rows}


def compare_reports(left_job, right_job):
    left, right = published(left_job), published(right_job)
    previous = {row['check']: row for row in left['checks']}
    current = {row['check']: row for row in right['checks']}
    details = []
    for label in dict.fromkeys([*previous, *current]):
        first, second = previous.get(label), current.get(label)
        if first is None:
            state = 'added'
        elif second is None:
            state = 'removed'
        elif any(first[field] != second[field] for field in ('group', 'band', 'limit', 'gain', 'delay')):
            state = 'different_condition'
        elif first['power'] == second['power'] and first['status'] == second['status']:
            state = 'same'
        else:
            state = 'changed'
        details.append({'check': label, 'state': state, 'previous': compact(first), 'current': compact(second)})
    return {'left_job': left['job'], 'right_job': right['job'], 'comparisons': details,
            'counts': dict(Counter(row['state'] for row in details))}


def compact(observed):
    if observed is None:
        return None
    return {key: observed[key] for key in ('group', 'band', 'delay', 'gain', 'limit', 'power', 'status')}
