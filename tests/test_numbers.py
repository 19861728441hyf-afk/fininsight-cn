import unittest

from fininsight_cn.numbers import growth, parse_cn_number, safe_div


class NumberParsingTests(unittest.TestCase):
    def test_chinese_units(self):
        self.assertEqual(parse_cn_number("1.25亿"), 125_000_000)
        self.assertEqual(parse_cn_number("320.5万"), 3_205_000)
        self.assertAlmostEqual(parse_cn_number("18.6%"), 0.186)
        self.assertEqual(parse_cn_number("-2.5亿"), -250_000_000)

    def test_missing_values(self):
        for value in [None, False, "False", "", "--", "nan"]:
            self.assertIsNone(parse_cn_number(value))

    def test_safe_calculations(self):
        self.assertEqual(safe_div(10, 2), 5)
        self.assertIsNone(safe_div(10, 0))
        self.assertAlmostEqual(growth(120, 100), 0.2)


if __name__ == "__main__":
    unittest.main()
