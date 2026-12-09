from texture_track.bench.contract import Alignment, checks, fixtures
from texture_track.protocol import Invalid
from support import Station


class TestWorkshop(Station):
    def test_witness_wrap_and_identity_are_visible(self):
        self.stage()
        given = Alignment.parse({'token': 'charge-61', 'reference': 3, 'mark': 0})
        self.assertEqual(given.observed, 1)
        run = self.install(token='charge-61')
        self.assertEqual(run['witness'], given.as_json())
        self.assertEqual(run['revision'], 1)
        self.assertEqual(run['delay'], 1)
        self.assertEqual(run['fixture'], 'tab')

    def test_fixture_must_be_authorized_for_the_job(self):
        self.stage()
        self.do('fixture', fixture='other', nominal=1)
        with self.assertRaisesRegex(Invalid, 'fixture_not_authorized'):
            self.install(fixture='other')
        self.assertEqual(self.do('preview', job='case')['options'][0]['fixture'], 'tab')
        self.assertFalse(self.do('receipt', job='case')['fitted'])

    def test_publish_before_fit_does_not_leave_report_state(self):
        self.stage()
        with self.assertRaisesRegex(Invalid, 'not_fitted'):
            self.do('publish', job='case')
        self.assertIsNone(self.do('receipt', job='case')['publication'])
        with self.assertRaisesRegex(Invalid, 'not_published'):
            self.do('audit', job='case', check='front-a', delay=0)
        self.install()
        self.assertEqual(self.do('publish', job='case')['checks'][0]['power'], '16')

    def test_after_current_measurement_correction_the_next_fit_uses_live_revision(self):
        self.stage()
        preview = self.do('preview', job='case')
        self.assertEqual(preview['revision'], 1)
        self.profile('part', [['front', 5, [3, 0, -3, 0], [0, 0, 0, 0]]])
        actual = self.install()
        self.assertEqual(actual['revision'], 2)
        batch = self.do('publish', job='case')
        self.assertEqual(batch['checks'][0]['power'], '36')
        self.assertEqual(batch['checks'][0]['weight'], 5)
        self.assertEqual(self.do('receipt', job='case')['publication'], batch)

    def test_group_removed_before_fit_rejects_without_taking_fixture(self):
        self.stage()
        self.profile('part', [['other', 1, [5, 0, 0, 0], [0, 0, 0, 0]]])
        with self.assertRaisesRegex(Invalid, 'group_not_measured'):
            self.install()
        self.assertTrue(self.database.fixture('tab')['available'])
        self.profile('part')
        self.assertEqual(self.install()['revision'], 3)
        self.assertEqual(self.database.fixture('tab')['available'], False)

    def test_grade_order_stays_as_list_after_round_trip(self):
        self.profile('part')
        self.do('fixture', fixture='tab', nominal=1)
        specs = [self.card('z'), self.card('a', band=2), self.card('x', gain='2/3')]
        self.do('order', job='case', profile='part', fixtures=['tab'], checks=specs)
        self.assertEqual([r['check'] for r in self.do('preview', job='case')['options'][0]['checks']], ['z', 'a', 'x'])
        self.install()
        self.assertEqual([r['check'] for r in self.do('publish', job='case')['checks']], ['z', 'a', 'x'])

    def test_fit_requires_new_job_after_successful_installation(self):
        self.stock_and_issue()
        with self.assertRaisesRegex(Invalid, 'already_fitted'):
            self.install(token='new-witness')
        self.assertEqual(self.do('receipt', job='case')['publication']['fit']['witness']['token'], 'reading')

    def test_conditions_validate_unique_grades_fixtures_and_group_names(self):
        for records, code in (([], 'invalid_checks'), ([self.card(), self.card()], 'duplicate_check'),
                              ([self.card(group='bad group')], 'invalid_group'),
                              ([self.card(band=3)], 'invalid_band')):
            with self.subTest(records=records), self.assertRaisesRegex(Invalid, code):
                checks(records)
        with self.assertRaisesRegex(Invalid, 'duplicate_fixture'):
            fixtures(['x', 'x'])

    def test_inspect_reports_weight_per_band_and_distinct_batches(self):
        separate = [['front', 4, [1, 0, -1, 0], [0, 0, 0, 0]], ['rear', 3, [2, 0, -2, 0], [0, 0, 0, 0]],
                    ['front', 11, [1, 0, -1, 0], [0, 0, 0, 0]]]
        self.profile('part', separate)
        observed = self.do('inspect', profile='part')
        self.assertEqual(observed['readings'], 3)
        self.assertEqual(observed['bands']['front']['1']['weight'], 15)
        self.assertEqual(observed['bands']['front']['1']['left'], 60)
        self.assertEqual(observed['bands']['rear']['2']['weight'], 3)

    def test_unavailable_fixture_is_removed_from_available_proposals(self):
        self.stage()
        self.do('fixture', fixture='tab', nominal=1, available=False)
        self.assertEqual(self.do('preview', job='case')['options'], [])
        self.assertIsNone(self.do('receipt', job='case')['publication'])
