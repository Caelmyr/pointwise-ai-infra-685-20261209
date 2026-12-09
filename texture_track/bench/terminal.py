from ..ledger import audit_book, compare_receipt, compare_reports, published, report_fields, summary_book
from ..protocol import Invalid, name
from ..signal import freeze, pairs, quarter, reduce, thaw
from .contract import Alignment, checks, fixtures
from .inspection import prior_view, read_item


class Bench:
    def __init__(self, database):
        self.database = database
        self.actions = {handler.__name__: handler for handler in (
            self.measure, self.fixture, self.order, self.preview, self.fit, self.publish,
            self.receipt, self.audit, self.audit_many, self.inspect, self.check, self.history, self.compare, self.ping,
        )}

    def run(self, request):
        if not isinstance(request, dict):
            raise Invalid('invalid_command')
        operation = request.get('op')
        if not isinstance(operation, str) or operation not in self.actions:
            raise Invalid('unknown_command')
        with self.database.write():
            return self.actions[operation](request)

    def measure(self, data):
        key = name(data['profile'], 'invalid_profile')
        records = pairs(data['readings'])
        measurements = reduce(records)
        revision = self.database.put_profile(key, freeze(measurements, joint=True), {'readings': len(records)})
        return {'profile': key, 'revision': revision, 'groups': list(measurements), 'readings': len(records)}

    def fixture(self, data):
        key = name(data['fixture'], 'invalid_fixture')
        nominal = quarter(data['nominal'])
        available = data.get('available', True)
        if type(available) is not bool:
            raise Invalid('invalid_availability')
        return self.database.put_fixture(key, nominal, available)

    def order(self, data):
        key = name(data['job'], 'invalid_job')
        stock = name(data['profile'], 'invalid_profile')
        profile = self.database.profile(stock)
        specs = checks(data['checks'])
        for check in specs:
            check.select(profile['details'])
        choices = fixtures(data['fixtures'])
        for fixture in choices:
            self.database.fixture(fixture)
        self.database.add_job(key, stock, [spec.as_json() for spec in specs], choices)
        return {'job': key, 'profile': stock, 'checks': len(specs), 'fixtures': choices}

    def preview(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        profile = self.database.profile(job['profile'])
        powers = thaw(profile['details'])
        specs = checks(job['checks'])
        previews = []
        for fixture in job['fixtures']:
            mount = self.database.fixture(fixture)
            if mount['available']:
                forecasts = [check.calculate(powers, mount['nominal']) for check in specs]
                previews.append({**mount, 'checks': forecasts})
        return {'job': key, 'revision': profile['revision'], 'options': previews}

    def fit(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        if job['fit'] is not None:
            raise Invalid('already_fitted')
        fixture = name(data['fixture'], 'invalid_fixture')
        if fixture not in job['fixtures']:
            raise Invalid('fixture_not_authorized')
        alignment = Alignment.parse(data['alignment'])
        mount = self.database.fixture(fixture)
        profile = self.database.profile(job['profile'])
        measurements = thaw(profile['details'])
        for check in checks(job['checks']):
            check.select(measurements)
        # The release follows the fitter's actual relative reading (mark minus
        # reference modulo four), never the card's catalog nominal used by
        # preview.  Joint moments are frozen so a reopened archive can audit
        # the exact paired residual at any legal delay or gain.
        observed = alignment.observed
        fit = {'fixture': fixture, 'delay': observed, 'nominal': mount['nominal'],
               'witness': alignment.as_json(), 'revision': profile['revision'],
               'snapshot': freeze(measurements, joint=True)}
        self.database.fit(key, alignment.token, fit)
        self.database.put_fixture(fixture, mount['nominal'], False)
        return {'job': key, **{field: value for field, value in fit.items() if field != 'snapshot'}}

    def publish(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        if job['publication'] is not None:
            return job['publication']
        fit = job['fit']
        if fit is None:
            raise Invalid('not_fitted')
        powers = thaw(fit['snapshot'])
        results = [check.calculate(powers, fit['delay']) for check in checks(job['checks'])]
        report = {'job': key, 'profile': job['profile'], 'fit': {key: v for key, v in fit.items() if key != 'snapshot'},
                  'checks': results}
        self.database.publish(key, report)
        return report

    def receipt(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        public_fit = {field: value for field, value in job['fit'].items() if field != 'snapshot'} if job['fit'] else None
        return report_fields({**job, 'fit': public_fit})

    def audit(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        published(job)
        return read_item(job, data)

    def audit_many(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        published(job)
        return prior_view(job, data['requests'])

    def inspect(self, data):
        key = name(data['profile'], 'invalid_profile')
        reading = self.database.profile(key)
        return {'profile': key, 'revision': reading['revision'], **reading['register'],
                'bands': freeze(thaw(reading['details']), joint=False)}

    def check(self, data):
        key = name(data['job'], 'invalid_job')
        job = self.database.order(key)
        return {**audit_book(job), 'reconciliation': compare_receipt(job)}

    def history(self, data):
        return {'entries': summary_book(self.database)}

    def compare(self, data):
        left = self.database.order(name(data['left_job'], 'invalid_left_job'))
        right = self.database.order(name(data['right_job'], 'invalid_right_job'))
        return compare_reports(left, right)

    def ping(self, data):
        return {'state': 'ready'}
