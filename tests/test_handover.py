import json

from texture_track.protocol import Invalid
from support import Station


class TestHandover(Station):
    def confine(self, tag, height, rules, phase=1):
        self.profile(tag, [['front', 1, [height, 0, -height, 0], [0, 0, 0, 0]]])
        self.do('fixture', fixture=tag, nominal=phase)
        self.do('order', job=tag, profile=tag, fixtures=[tag], checks=rules)
        self.install(job=tag, fixture=tag, token='look-' + tag, reference=0, mark=phase)
        return self.do('publish', job=tag)

    def test_repeat_of_identical_release_uses_same_conditions_and_powers(self):
        original = [self.card('a', gain='4/2'), self.card('b', band=2)]
        self.confine('first', 2, original)
        self.confine('second', 2, original)
        before = self.do('compare', left_job='first', right_job='second')
        self.reopen()
        after = self.do('compare', left_job='first', right_job='second')
        self.assertEqual(before, after)
        self.assertEqual(before['counts'], {'same': 2})
        self.assertEqual([row['check'] for row in before['comparisons']], ['a','b'])

    def test_compare_distinguishes_same_conditions_different_readings(self):
        checks = [self.card('a', limit=20), self.card('b', band=2)]
        initial = self.confine('begin', 2, checks)
        final = self.confine('later', 3, checks)
        self.assertEqual(initial['checks'][0]['status'], 'eligible')
        self.assertEqual(final['checks'][0]['status'], 'held')
        rec = self.do('compare', left_job='begin', right_job='later')
        self.assertEqual(rec['counts'], {'changed':1, 'same':1})
        a, b = rec['comparisons']
        self.assertEqual((a['previous']['power'], a['current']['power']), ('16', '36'))
        self.assertEqual(b['current']['band'], 2)

    def test_compare_changed_gain_or_phase_even_if_readings_match(self):
        self.confine('first', 2, [self.card('gain', gain=3), self.card('phase')], phase=1)
        self.confine('second', 2, [self.card('gain', gain=2), self.card('phase')], phase=3)
        rec = self.do('compare', left_job='first', right_job='second')
        self.assertEqual(rec['counts'], {'different_condition':2})
        self.assertEqual([row['previous']['delay'] for row in rec['comparisons']], [1,1])
        self.assertEqual([row['current']['delay'] for row in rec['comparisons']], [3,3])

    def test_compare_reports_checks_removed_and_added_in_a_stable_order(self):
        self.confine('previous', 5, [self.card('c'), self.card('z')])
        self.confine('current', 5, [self.card('z'), self.card('a')])
        rec = self.do('compare', left_job='previous', right_job='current')
        self.assertEqual([row['check'] for row in rec['comparisons']], ['c','z','a'])
        self.assertEqual([row['state'] for row in rec['comparisons']], ['removed','same','added'])
        self.assertEqual(rec['comparisons'][0]['current'], None)
        self.assertEqual(rec['comparisons'][2]['previous'], None)

    def test_comparison_requires_actual_receipt_for_both_jobs(self):
        self.confine('first', 3, [self.card()])
        self.stage(entry='waiting')
        with self.assertRaisesRegex(Invalid, 'not_published'):
            self.do('compare', left_job='first', right_job='waiting')
        self.assertIsNone(self.do('receipt', job='waiting')['publication'])

    def test_comparison_exposes_exact_later_current_result_through_terminal(self):
        first = self.confine('live-a', 1, [self.card('alpha', limit=10)])
        second = self.confine('live-b', 2, [self.card('alpha', limit=10)])
        request = {'op':'compare','left_job':'live-a','right_job':'live-b'}
        result = self.cli([request])
        observed = json.loads(result.stdout)
        delta = observed['comparisons'][0]
        self.assertTrue(observed['ok'])
        self.assertEqual(delta['previous']['power'], first['checks'][0]['power'])
        self.assertEqual(delta['current']['power'], second['checks'][0]['power'])
        self.assertEqual(delta['previous']['status'], 'eligible')
        self.assertEqual(delta['current']['status'], 'held')
