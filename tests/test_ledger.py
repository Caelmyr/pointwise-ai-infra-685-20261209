import json

from texture_track.ledger.readback import inspect_joint
from texture_track.ledger.verification import compare_receipt
from texture_track.protocol import Invalid
from support import Station


class TestLedger(Station):
    def test_duplicate_witness_rolls_back_second_installation(self):
        # TRAP-57
        self.stage(fixture='first')
        self.install(fixture='first')
        self.stage(profile='part-two', entry='second-job', fixture='second')
        with self.assertRaisesRegex(Invalid, 'witness_already_used'):
            self.install(job='second-job', fixture='second')
        self.assertTrue(self.database.fixture('second')['available'])
        receipt = self.do('receipt', job='second-job')
        self.assertFalse(receipt['fitted'])
        self.assertEqual(self.install(job='second-job', fixture='second', token='new-token')['revision'], 1)

    def test_publication_and_later_live_correction_are_independent(self):
        initial = self.stock_and_issue()
        self.profile('part', [['front', 2, [9, 0, -9, 0], [0, 0, 0, 0]]])
        self.reopen()
        cold = self.do('receipt', job='case')
        self.assertEqual(cold['publication'], initial)
        self.assertEqual(self.do('inspect', profile='part')['revision'], 2)
        alt = self.do('audit', job='case', check='front-a', delay=3, gain='0.25')
        self.assertEqual(alt['power'], '16')
        self.assertEqual(alt['revision'], 1)
        self.assertEqual(alt['delay'], 3)

    def test_cold_query_does_not_repeat_real_installation(self):
        original = self.stock_and_issue()
        self.reopen()
        self.assertFalse(self.database.fixture('tab')['available'])
        self.assertEqual(self.do('publish', job='case'), original)
        self.assertEqual(self.database.connection.execute('SELECT count(*) FROM used_witness').fetchone()[0], 1)

    def test_bulk_audit_is_ordered_and_equivalent_to_individual_commands(self):
        self.stock_and_issue()
        items = [{'check': 'front-a', 'delay': 2, 'gain': '4/3'}, {'check': 'front-a', 'delay': 0, 'gain': '2'},
                 {'check': 'front-a', 'delay': 2, 'gain': '1'}]
        together = self.do('audit_many', job='case', requests=items)
        separately = [self.do('audit', job='case', **item) for item in items]
        identity = {key: together[key] for key in ('job', 'fixture', 'revision')}
        self.assertEqual([{**identity, **item} for item in together['results']], separately)
        self.assertEqual([item['gain'] for item in together['results']], ['4/3', '2', '1'])

    def test_bulk_audit_rejects_canonically_repeated_requests(self):
        release = self.stock_and_issue()
        duplicate = [{'check': 'front-a', 'delay': 0, 'gain': '0.50'},
                     {'check': 'front-a', 'delay': 0, 'gain': '1/2'}]
        with self.assertRaisesRegex(Invalid, 'duplicate_audit_request'):
            self.do('audit_many', job='case', requests=duplicate)
        with self.assertRaisesRegex(Invalid, 'unknown_check'):
            self.do('audit', job='case', check='not-real', delay=0)
        self.assertEqual(self.do('receipt', job='case')['publication'], release)

    def test_copied_receipt_change_is_detected_by_fresh_check(self):
        self.stock_and_issue()
        self.assertEqual(self.do('check', job='case')['reconciliation']['state'], 'consistent')
        report = self.database.order('case')['publication']
        report['checks'][0]['power'] = '999'
        self.database.connection.execute('UPDATE job SET publication=?', (json.dumps(report),))
        self.reopen()
        undo = self.do('check', job='case')['reconciliation']
        self.assertEqual(undo['errors'], ['inconsistent_published_reading'])
        self.assertEqual(undo['state'], 'inconsistent')

    def test_signature_check_distinguishes_missing_and_impossible_info(self):
        data = {'front': {'1': {'weight': 1,'left': 4,'right': 4,'real': 4,'imag': 4},
                          '2': {'weight': 1,'left': 4,'right': 4}}}
        summary, = inspect_joint(data)
        a, b = summary['frequencies']
        self.assertEqual((a['evidence'], a['consistent']), ('joint', False))
        self.assertEqual((b['evidence'], b['consistent']), ('marginal', True))

    def test_reconciliation_flags_inconsistent_report_identifiers(self):
        self.stock_and_issue()
        record = self.database.order('case')
        record['publication']['job'] = 'invalid-job'
        record['publication']['fit']['revision'] = 9
        proof = compare_receipt(record)
        self.assertEqual(proof['errors'], ['incorrect_publication_key','incorrect_published_fit'])
        self.assertEqual(proof['entry_counts'], {'eligible': 1})

    def test_a_failed_transaction_keeps_prior_profile_revision(self):
        before = self.profile('part')
        with self.assertRaisesRegex(RuntimeError, 'simulated interrupted shift'):
            with self.database.write():
                self.database.put_profile('part', {}, {})
                raise RuntimeError('simulated interrupted shift')
        self.assertEqual(self.do('inspect', profile='part')['revision'], before['revision'])

    def test_history_reports_unissued_job_separately_from_held_outcome(self):
        self.stage(entry='z-open', profile='pending-surface', fixture='slot-b')
        self.stage(entry='a-dispatch', profile='other-surface', fixture='slot-a', limit=0)
        self.install(job='a-dispatch', fixture='slot-a')
        done = self.do('publish', job='a-dispatch')
        self.assertEqual(done['checks'][0]['status'], 'held')
        rows = self.do('history')['entries']
        self.assertEqual([r['job'] for r in rows], ['a-dispatch', 'z-open'])
        self.assertEqual(rows[0]['counts'], {'held': 1})
        self.assertFalse(rows[1]['published'])

    def test_an_audit_neither_refreshes_mount_catalog_nor_changes_publication(self):
        original = self.stock_and_issue()
        self.do('fixture', fixture='tab', nominal=3, available=True)
        sample = {'op':'audit', 'job':'case', 'check':'front-a', 'delay':0}
        before = json.loads(self.cli([sample]).stdout)
        self.assertEqual(before['power'], '16')
        self.assertEqual(before['revision'], 1)
        self.assertEqual(self.do('receipt', job='case')['publication'], original)
        self.assertEqual(self.database.fixture('tab'), {'fixture':'tab','nominal':3,'available':True})

    def test_separate_profiles_have_independent_measurement_revisions(self):
        initial = self.profile('batch-first')
        separate = self.profile('batch-second')
        self.assertEqual(initial['revision'], separate['revision'])
        self.profile('batch-first')
        self.reopen()
        self.assertEqual(self.do('inspect', profile='batch-first')['revision'], 2)
        self.assertEqual(self.do('inspect', profile='batch-second')['revision'], 1)
