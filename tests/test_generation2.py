"""Second-generation contract: paired-phase residuals, real mounting delays,
durable reopen audits and pending reads for marginal-only archives.

These scenarios translate the shift-handover brief into executable checks.
They run alongside the first-generation suite via ``unittest discover``.
"""
import json
from fractions import Fraction

from texture_track.ledger.database import encode
from texture_track.signal import reduce, pairs
from support import Station

# A and B have identical probe energy for band 1 (16 ticks squared) but B is
# a quarter-turn phase offset: A=(4,0), B=(0,-4), cross C=(0,16).
PHASE_PAIR = [['ring', 1, [2, 0, -2, 0], [0, 2, 0, -2]]]


class TestPairedResiduals(Station):
    def test_equal_energies_still_give_delay_dependent_exact_residual(self):
        stat = reduce(pairs(PHASE_PAIR))['ring']['1']
        # Energy-only marginal is phase-blind and stays constant.
        self.assertEqual(str(stat.marginal(Fraction(1))), '32')
        expected_gain_one = {0: '32', 1: '0', 2: '32', 3: '64'}
        expected_half = {0: '20', 1: '4', 2: '20', 3: '36'}
        for delay in range(4):
            self.assertEqual(str(stat.judging_power(1, delay, Fraction(1))),
                             expected_gain_one[delay])
            self.assertEqual(str(stat.judging_power(1, delay, Fraction(1, 2))),
                             expected_half[delay])
        self.assertEqual(stat.cross(1, 1), 16)
        self.assertEqual(stat.cross(1, 3), -16)

    def test_publish_uses_witness_phase_instead_of_preview_nominal(self):
        self.profile('circ', PHASE_PAIR)
        self.do('fixture', fixture='card-zero', nominal=0)
        self.do('order', job='shift', profile='circ', fixtures=['card-zero'], checks=[
            self.card('edge', group='ring', limit=0),
            self.card('gain-held', group='ring', limit=10, gain=2),
        ])
        preview = self.do('preview', job='shift')
        forecast = {row['check']: row for row in preview['options'][0]['checks']}
        # Preview grades at the card's nominal phase (0) -> 32, off the line.
        self.assertEqual((forecast['edge']['delay'], forecast['edge']['power'],
                          forecast['edge']['status']), (0, '32', 'held'))

        fit = self.install(job='shift', fixture='card-zero', token='wrap-1',
                           reference=0, mark=1)  # observed = (1-0) mod 4 = 1
        self.assertEqual(fit['delay'], 1)
        self.assertEqual(fit['nominal'], 0)
        self.assertEqual(fit['witness']['token'], 'wrap-1')

        report = self.do('publish', job='shift')
        by = {row['check']: row for row in report['checks']}
        # Actual alignment d=1 rotates B onto A: residual exactly 0, and the
        # limit 0 is met on the line (equality is eligible).
        self.assertEqual((by['edge']['delay'], by['edge']['power'],
                          by['edge']['status']), (1, '0', 'eligible'))
        # The gain-2 check at the same mounting keeps a real held band.
        self.assertEqual((by['gain-held']['delay'], by['gain-held']['power'],
                          by['gain-held']['status']), (1, '16', 'held'))

        receipt = self.do('receipt', job='shift')
        self.assertEqual(receipt['publication'], report)
        book = self.do('check', job='shift')
        self.assertEqual(book['reconciliation']['state'], 'consistent')
        self.assertEqual(book['evidence'], 'joint')
        self.assertEqual((book['observed_phase'], book['actual_phase'],
                          book['nominal_phase']), (1, 1, 0))
        counts = self.do('history')['entries'][0]['counts']
        self.assertEqual(counts, {'eligible': 1, 'held': 1})

    def test_two_installable_fixtures_are_a_real_choice_and_preview_lives_on(self):
        self.profile('circ', PHASE_PAIR)
        self.do('fixture', fixture='alpha', nominal=0)
        self.do('fixture', fixture='beta', nominal=3)
        self.do('order', job='choose', profile='circ', fixtures=['alpha', 'beta'],
                checks=[self.card('q', group='ring', limit=0)])

        preview = self.do('preview', job='choose')
        options = preview['options']
        self.assertEqual([o['fixture'] for o in options], ['alpha', 'beta'])
        self.assertEqual([o['checks'][0]['power'] for o in options], ['32', '64'])
        self.assertTrue(all(o['checks'][0]['status'] == 'held' for o in options))

        # Select beta by the original terminal command; its witness reads 1 even
        # though the card nominal is 3.
        fit = self.install(job='choose', fixture='beta', token='choose-beta',
                           reference=3, mark=0)
        self.assertEqual((fit['fixture'], fit['delay'], fit['nominal']), ('beta', 1, 3))
        report = self.do('publish', job='choose')
        self.assertEqual(report['fit']['fixture'], 'beta')
        self.assertEqual(report['fit']['delay'], 1)
        self.assertEqual(report['checks'][0]['power'], '0')
        self.assertEqual(report['checks'][0]['status'], 'eligible')

        # The choice is durable in the receipt and the held/eligible bands stay
        # inspectable; preview still answers with the remaining card.
        receipt = self.do('receipt', job='choose')
        self.assertEqual(receipt['publication']['fit']['fixture'], 'beta')
        after = self.do('preview', job='choose')
        self.assertEqual([o['fixture'] for o in after['options']], ['alpha'])

        # The other card can still be chosen for a fresh job on the same stock.
        self.do('order', job='choose-alpha', profile='circ', fixtures=['alpha'],
               checks=[self.card('q', group='ring', limit=0)])
        fit_a = self.install(job='choose-alpha', fixture='alpha', token='choose-alpha',
                             reference=0, mark=1)
        self.assertEqual((fit_a['fixture'], fit_a['delay'], fit_a['nominal']),
                         ('alpha', 1, 0))
        report_a = self.do('publish', job='choose-alpha')
        self.assertEqual(report_a['checks'][0]['power'], '0')
        self.assertEqual(self.do('receipt', job='choose-alpha')['publication'], report_a)

    def test_reopen_audits_another_delay_or_gain_while_keeping_original_release(self):
        self.profile('circ', PHASE_PAIR)
        self.do('fixture', fixture='card-zero', nominal=0)
        self.do('order', job='reopen', profile='circ', fixtures=['card-zero'], checks=[
            self.card('edge', group='ring', limit=0),
            self.card('gain-held', group='ring', limit=10, gain=2),
        ])
        self.install(job='reopen', fixture='card-zero', token='reopen-tok',
                     reference=0, mark=1)
        original = self.do('publish', job='reopen')

        self.reopen()
        self.assertEqual(self.do('receipt', job='reopen')['publication'], original)

        powers = [self.do('audit', job='reopen', check='edge', delay=d)['power']
                  for d in range(4)]
        self.assertEqual(powers, ['32', '0', '32', '64'])
        half = self.do('audit', job='reopen', check='edge', delay=1, gain='1/2')
        self.assertEqual(half['power'], '4')
        self.assertEqual(half['revision'], 1)

        many = self.do('audit_many', job='reopen', requests=[
            {'check': 'gain-held', 'delay': 1},
            {'check': 'edge', 'delay': 3, 'gain': '0.25'},
            {'check': 'edge', 'delay': 1},
        ])
        self.assertEqual([r['power'] for r in many['results']], ['16', '25', '0'])
        self.assertEqual([r['check'] for r in many['results']],
                         ['gain-held', 'edge', 'edge'])
        book = self.do('check', job='reopen')
        self.assertEqual(book['reconciliation']['state'], 'consistent')
        self.assertEqual(book['evidence'], 'joint')
        # The original publication was not rewritten by the audits.
        self.assertEqual(self.do('receipt', job='reopen')['publication'], original)

    def test_old_marginal_archive_returns_pending_for_unverifiable_readings(self):
        # First-generation archives froze only weight/left/right and stored the
        # catalog nominal as the mounting delay.  Seed one directly.
        conn = self.database.connection
        marginal = {'ring': {'1': {'weight': 1, 'left': 16, 'right': 16},
                             '2': {'weight': 1, 'left': 0, 'right': 0}}}
        old_checks = [{'check': 'c', 'group': 'ring', 'band': 1,
                       'limit': '100', 'gain': '1'}]
        old_fit = {'fixture': 'old-tab', 'delay': 0,
                   'witness': {'token': 'old-witness', 'reference': 0, 'mark': 0},
                   'revision': 1, 'snapshot': marginal}
        old_report = {'job': 'old-job', 'profile': 'old-part',
                      'fit': {k: v for k, v in old_fit.items() if k != 'snapshot'},
                      'checks': [{'check': 'c', 'group': 'ring', 'band': 1,
                                  'limit': '100', 'gain': '1', 'delay': 0, 'weight': 1,
                                  'power': '32', 'status': 'eligible'}]}
        conn.execute('INSERT INTO stock VALUES (?, 1, ?, ?)',
                     ('old-part', encode(marginal), encode({'readings': 1})))
        conn.execute('INSERT INTO fixture VALUES (?, ?, ?)', ('old-tab', 0, 0))
        conn.execute('INSERT INTO job (name, stock, request, fixtures, fit, publication) '
                     'VALUES (?, ?, ?, ?, ?, ?)',
                     ('old-job', 'old-part', encode(old_checks), encode(['old-tab']),
                      encode(old_fit), encode(old_report)))
        conn.execute('INSERT INTO used_witness VALUES (?, ?)', ('old-witness', 'old-job'))

        receipt = self.do('receipt', job='old-job')
        self.assertEqual(receipt['publication'], old_report)

        pending = self.do('audit', job='old-job', check='c', delay=1)
        self.assertIsNone(pending['power'])
        self.assertEqual(pending['status'], 'pending')

        darkened = self.do('audit', job='old-job', check='c', delay=2, gain=0)
        self.assertEqual(darkened['power'], '16')
        self.assertEqual(darkened['status'], 'eligible')

        many = self.do('audit_many', job='old-job', requests=[
            {'check': 'c', 'delay': 0},
            {'check': 'c', 'delay': 3, 'gain': '0'},
        ])
        self.assertEqual([r['status'] for r in many['results']], ['pending', 'eligible'])
        self.assertEqual(many['results'][1]['power'], '16')

        book = self.do('check', job='old-job')
        self.assertEqual(book['evidence'], 'marginal')
        self.assertEqual(book['reconciliation']['state'], 'consistent')
        # Repeating publish hands back the durable original report.
        self.assertEqual(self.do('publish', job='old-job'), old_report)

    def test_terminal_replies_line_by_line_with_correct_release(self):
        script = b''.join(json.dumps(row).encode() + b'\n' for row in [
            {'op': 'measure', 'profile': 'circ', 'readings': PHASE_PAIR},
            {'op': 'fixture', 'fixture': 'card-zero', 'nominal': 0},
            {'op': 'order', 'job': 'cli-job', 'profile': 'circ',
             'fixtures': ['card-zero'],
             'checks': [{'check': 'edge', 'group': 'ring', 'band': 1, 'limit': 0}]},
            {'op': 'fit', 'job': 'cli-job', 'fixture': 'card-zero',
             'alignment': {'token': 'cli-token', 'reference': 3, 'mark': 0}},
            {'op': 'publish', 'job': 'cli-job'},
        ])
        process = self.cli(script)
        self.assertEqual(process.stderr, b'')
        answers = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertTrue(all(answer['ok'] for answer in answers))
        published = answers[-1]
        self.assertEqual(published['fit']['delay'], 1)
        self.assertEqual(published['checks'][0]['power'], '0')
        self.assertEqual(published['checks'][0]['status'], 'eligible')
