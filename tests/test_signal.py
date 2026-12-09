from fractions import Fraction
from itertools import permutations
import random
import unittest

from texture_track.signal.power import BandPower, freeze, gain, quarter, reduce, thaw, threshold
from texture_track.signal.quadrature import amplitude, pairs, turn
from texture_track.protocol import Invalid


class TestSignal(unittest.TestCase):
    def test_rebin_and_common_phase_preserve_cross_totals(self):
        # TRAP-60
        a, b = [1, 3, -7, 4], [-2, 5, 1, 0]
        control = reduce(pairs([['front', 13, a, b]]))
        for shift in range(4):
            ac, bc = a[shift:] + a[:shift], b[shift:] + b[:shift]
            varied = [['front', 6, ac, bc], ['front', 2, ac, bc], ['front', 5, ac, bc]]
            for ordering in permutations(varied):
                self.assertEqual(reduce(pairs(list(ordering))), control)
        one_side = reduce(pairs([['front', 13, a[1:] + a[:1], b]]))
        self.assertNotEqual(control, one_side)

    def test_exact_gain_forms_survive_normalization(self):
        # TRAP-31
        values = [('1/3', '1/3'), ('3.33', '333/100'), ('64', '64'), (0, '0'),
                  ('0.000000000001', '1/1000000000000')]
        for value, expected in values:
            with self.subTest(value=value):
                self.assertEqual(str(gain(value)), expected)
                self.assertEqual(gain(expected), gain(value))
        huge = '999999999999999999999999.999999999999'
        self.assertEqual(threshold(str(threshold(huge))), threshold(huge))

    def test_four_phase_rotation_has_declared_order(self):
        expected = ((4, -7), (7, 4), (-4, 7), (-7, -4))
        for position in range(-20, 21):
            self.assertEqual(turn(4, -7, position), expected[position % 4])
        self.assertEqual(amplitude([3, -4, -3, 1], 1), (6, 5))
        self.assertEqual(amplitude([3, -4, -3, 1], 2), (3, 0))

    def test_four_stop_moments_match_separate_complex_oracle(self):
        gen = random.Random(20138)
        roots = (1, -1j, -1, 1j)
        for count in range(1, 38):
            original = [['front', gen.randint(1, 13), [gen.randint(-7, 7) for _ in range(4)],
                         [gen.randint(-9, 9) for _ in range(4)]] for _ in range(count)]
            got = reduce(pairs(original))['front']
            for band in (1, 2):
                co = 0j
                power_a = power_b = weights = 0
                for _, weight, a, b in original:
                    aa = sum(y * roots[i * band % 4] for i, y in enumerate(a))
                    bb = sum(y * roots[i * band % 4] for i, y in enumerate(b))
                    co += weight * aa * bb.conjugate()
                    power_a += weight * round(abs(aa) ** 2)
                    power_b += weight * round(abs(bb) ** 2)
                    weights += weight
                row = got[str(band)]
                self.assertEqual(row, BandPower(weights, power_a, power_b, int(co.real), int(co.imag)))
                self.assertEqual(row.marginal(Fraction(1, 3)), Fraction(9 * power_a + power_b, 9 * weights))

    def test_roundtrip_fields_keep_phase_known_and_separate_weight(self):
        cells = reduce(pairs([['rear', 9, [3, 4, 5, 6], [-6, 7, 8, 0]],
                              ['front', 14, [-3, 4, 5, -6], [6, 7, -8, 9]]]))
        self.assertEqual(list(cells), ['front', 'rear'])
        self.assertEqual(thaw(freeze(cells, True)), cells)
        limits = thaw(freeze(cells, False))
        self.assertIsNone(limits['rear']['1'].cross(1, 0))
        self.assertEqual(limits['rear']['1'].weight, 9)

    def test_bad_weights_and_bounds_have_reproducible_errors(self):
        tracer = [1, 2, 3, 4]
        impossible = [(['f', 0, tracer, tracer], 'invalid_weight'),
                      (['f', True, tracer, tracer], 'invalid_weight'),
                      (['f', 1, [1, 2, 3], tracer], 'invalid_four_phase_reading'),
                      (['f', 1, [1, 2, 3, 10_000_001], tracer], 'invalid_height'),
                      (['f'], 'invalid_pair')]
        for line, error in impossible:
            with self.subTest(line=line), self.assertRaisesRegex(Invalid, error):
                pairs([line])
        with self.assertRaisesRegex(Invalid, 'invalid_readings'):
            pairs([])

    def test_ratio_domains_reject_floats_and_nonfinite_strings(self):
        for invalid in (False, 0.5, '0/0', '2e1', 'NaN', -1, 65):
            with self.subTest(value=invalid), self.assertRaisesRegex(Invalid, 'invalid_gain'):
                gain(invalid)
        for invalid in (-1, 4, 1.5, True, '1'):
            with self.subTest(value=invalid), self.assertRaisesRegex(Invalid, 'invalid_phase'):
                quarter(invalid)

    def test_empty_b_probe_increases_residual_only_from_the_left(self):
        stat = reduce(pairs([['front', 8, [1, 0, -1, 0], [0, 0, 0, 0]]]))['front']['1']
        for delay in range(4):
            self.assertEqual(stat.judging_power(1, delay, Fraction(16, 3)), 4)
            self.assertEqual(stat.cross(1, delay), 0)
