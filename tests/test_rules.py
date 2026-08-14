import unittest

from fininsight_cn.metrics import calculate_metrics
from fininsight_cn.rules import evaluate_rules, risk_summary


class RiskRuleTests(unittest.TestCase):
    def test_profit_cashflow_divergence(self):
        records = [
            {
                "year": 2023, "operating_revenue": 100, "net_profit": 10,
                "operating_cashflow": 12, "total_assets": 100, "total_liabilities": 30,
                "equity": 70, "current_assets": 50, "current_liabilities": 25,
            },
            {
                "year": 2024, "operating_revenue": 120, "net_profit": 20,
                "operating_cashflow": 5, "total_assets": 120, "total_liabilities": 35,
                "equity": 85, "current_assets": 55, "current_liabilities": 25,
            },
        ]
        findings = evaluate_rules(calculate_metrics(records))
        ids = {item.rule_id for item in findings}
        self.assertIn("R01", ids)
        self.assertIn("R02", ids)
        score, level = risk_summary(findings)
        self.assertGreater(score, 0)
        self.assertEqual(level, "高")

    def test_clean_case_can_be_low_risk(self):
        records = [
            {
                "year": 2023, "operating_revenue": 100, "net_profit": 20,
                "operating_cashflow": 22, "total_assets": 100, "total_liabilities": 20,
                "equity": 80, "current_assets": 60, "current_liabilities": 20,
                "gross_margin_reported": 0.5,
            },
            {
                "year": 2024, "operating_revenue": 110, "net_profit": 22,
                "operating_cashflow": 24, "total_assets": 108, "total_liabilities": 21,
                "equity": 87, "current_assets": 65, "current_liabilities": 20,
                "gross_margin_reported": 0.51,
            },
        ]
        findings = evaluate_rules(calculate_metrics(records))
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
