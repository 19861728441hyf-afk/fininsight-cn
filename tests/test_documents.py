import unittest

from fininsight_cn.documents import find_document_signals


class DocumentSignalTests(unittest.TestCase):
    def test_modified_opinion_and_going_concern(self):
        pages = [
            "审计报告正文。我们对该公司财务报表出具保留意见。",
            "公司持续经营能力存在重大不确定性，管理层正在制定改善计划。",
        ]
        findings = find_document_signals(pages, "sample.pdf")
        ids = {finding.rule_id for finding in findings}
        self.assertEqual(ids, {"D01", "D02"})
        self.assertIn("第1页", findings[0].evidence[0])

    def test_unmodified_opinion_is_not_false_positive(self):
        findings = find_document_signals(["审计机构出具了标准无保留意见。"], "clean.pdf")
        self.assertEqual(findings, [])

    def test_not_applicable_accounting_firm_change_is_not_flagged(self):
        text = "审计期间改聘会计师事务所的情况说明 □适用 √不适用"
        findings = find_document_signals([text], "annual-report.pdf")
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
