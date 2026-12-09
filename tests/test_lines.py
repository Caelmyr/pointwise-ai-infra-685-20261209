from io import BytesIO
import json

from texture_track.protocol import FRAME_MAX, decode
from texture_track.workload import normal, write
from support import Station


class TestLines(Station):
    def test_full_frame_oversize_then_valid(self):
        # TRAP-58
        ping = b'{"op":"ping"}'
        full = ping + b' ' * (FRAME_MAX - len(ping))
        data = b'\n'.join((full, full + b' ', ping))
        process = self.cli(data)
        self.assertEqual(process.stderr, b'')
        self.assertEqual([json.loads(line) for line in process.stdout.splitlines()], [
            {'ok': True, 'state': 'ready'}, {'ok': False, 'error': 'oversize'}, {'ok': True, 'state': 'ready'},
        ])

    def test_incomplete_utf8_resynchronizes(self):
        # TRAP-56
        raw = b'{"op":"ping","remark":"\xe6\xb5"}\n{"op":"ping"}\n'
        result = self.cli(raw)
        self.assertEqual([json.loads(x) for x in result.stdout.splitlines()],
                         [{'ok': False, 'error': 'invalid_json'}, {'ok': True, 'state': 'ready'}])

    def test_unterminated_valid_boundary_consumes_one_response(self):
        data = b'{"op":"ping"}'
        fit = data + b' ' * (FRAME_MAX - len(data))
        self.assertEqual(list(decode(BytesIO(fit))), [({'op': 'ping'}, None)])
        self.assertEqual(list(decode(BytesIO(fit + b' '))), [(None, 'oversize')])

    def test_invalid_data_and_missing_fields_recover(self):
        source = (b'{"op":}\n[]\n{"op":"missing"}\n{"op":"receipt"}\n'
                  b'{"op":"ping","note":NaN}\n{"op":"ping"}\n')
        process = self.cli(source)
        got = [json.loads(line).get('error') for line in process.stdout.splitlines()]
        self.assertEqual(got, ['invalid_json', 'invalid_command', 'unknown_command','missing_field','invalid_json',None])

    def test_workload_emits_single_batch_with_reusable_job_keys(self):
        script = list(normal(44))
        self.assertEqual(len(script[0]['readings']), 44)
        self.assertEqual({row[0] for row in script[0]['readings']}, {'rim','shoulder'})
        process = self.cli(script)
        responses = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertTrue(all(row['ok'] for row in responses))
        self.assertEqual(responses[-1]['revision'], 1)
        self.assertEqual(len(responses[-1]['results']), 2)

    def test_workload_writer_accepts_byte_exact_padding(self):
        out = BytesIO()
        write(out, 4, True)
        raw, *remaining = out.getvalue().splitlines()
        self.assertEqual(len(raw), FRAME_MAX)
        self.assertEqual(len(json.loads(raw)['readings']), 4)
        self.assertEqual(json.loads(remaining[4])['op'], 'fit')

    def test_ping_after_full_application_workflow_reads_current_sqlite(self):
        current = list(normal(32))
        current.extend([{'op':'check','job':'complete'}, {'op':'history'}, {'op':'ping'}])
        answers = [json.loads(line) for line in self.cli(current).stdout.splitlines()]
        self.assertEqual(len(answers), len(current))
        self.assertTrue(all(row['ok'] for row in answers))
        check, history, ping = answers[-3:]
        self.assertEqual(check['reconciliation']['state'], 'consistent')
        self.assertEqual(history['entries'][0]['job'], 'complete')
        self.assertEqual(ping, {'ok':True,'state':'ready'})
