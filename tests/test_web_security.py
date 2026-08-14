from io import BytesIO

from fastapi import UploadFile

import pytest

from fininsight_cn.web import report, store_supplemental_pdf


def test_rejects_fake_pdf_before_analysis():
    upload = UploadFile(file=BytesIO(b"not a pdf"), filename="evidence.pdf")
    with pytest.raises(ValueError, match="不是有效PDF"):
        store_supplemental_pdf(upload, "600519")


def test_report_identifier_cannot_escape_report_store():
    response = report("../../outside")
    assert response.status_code == 200
    assert "报告不存在" in response.body.decode("utf-8")
