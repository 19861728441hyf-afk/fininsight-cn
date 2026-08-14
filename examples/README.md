# 示例输出

`600519/` 是使用公开财务数据、未配置 LLM Key、未启用年报下载生成的可复现演示包：

- `html/index.html`：带图表和指标底稿的网页报告；
- `report.pdf`：正式 A4 PDF；
- `summary.json`：风险结论、产物状态和自动质量检查结果。

重新生成一次分析后，可运行：

```powershell
$env:PYTHONPATH="src"
python scripts/export_example.py
```

示例仅用于展示软件输出，不构成审计结论或投资建议。公开接口更新可能导致不同日期的数字与风险结果发生变化。
