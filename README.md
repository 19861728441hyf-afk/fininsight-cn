# 财报智评 · FinInsight-CN

> 面向中国上市公司的证据驱动财报研究工作台。独立实现，MIT License。

输入 A 股代码，系统会创建后台研究任务，实时展示各执行节点的轨迹，自动获取公开财务数据、执行确定性异常诊断，并归档网页报告与正式 A4 PDF。

## 为什么不是“让大模型读财报”

财务数字由 Python 确定性计算，异常结论由可测试规则触发，年报信号保留页码证据；大模型只在最后一层基于已核验数据组织文字。没有 Key、模型超时或 PDF 排版失败时，核心分析仍能交付。

```mermaid
flowchart LR
    A[证券代码 / 年报 PDF] --> B[公开数据与缓存]
    B --> C[统一财务数据层]
    C --> D[确定性指标]
    D --> E[14 条异常规则]
    A --> F[文档证据扫描]
    F --> E
    E --> G[可选 LLM 叙述]
    E --> H[HTML / 图表 / PDF]
    G --> H
    H --> I[交付质量门禁]
```

## 产品能力

- 自动获取资产负债表、利润表、现金流量表和财务摘要；
- 统一中文金额单位并缓存原始数据；
- 计算增长、盈利、现金质量、偿债和营运指标；
- 执行可解释的财报异常规则；
- 可选上传年报或审计报告，抽取页码证据后自动删除暂存原文件；
- 客户端式工作台、任务中心、实时活动流和报告中心；
- 生成 300dpi 专业图表、HTML 报告与正式 A4 PDF；
- PDF 生成后自动执行版式、图表、文件完整性 Design QA；
- 数据源失败时使用本地缓存降级；
- 图表、模板或 PDF 失败时分级保留可审阅产物；
- 执行轨迹区分确定性组件与可选 LLM，不伪装自治 Agent；
- 无需本地大模型，核心计算无需 API Key。

## 启动

Windows 最简单的方式：双击 `打开财报智评.cmd`。启动器会自动创建虚拟环境、安装或更新依赖、等待健康检查并打开浏览器。停止时双击 `停止财报智评.cmd`。

也可以手工启动：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH="src"
.\.venv\Scripts\python -m fininsight_cn.web
```

浏览器访问 `http://127.0.0.1:8790`，健康检查为 `GET /health`。

## 测试

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH="src"
python -m pytest -q
```

如需大模型深度解读，复制 `.env.example` 为 `.env` 并填写一个 OpenAI 兼容接口的 Key。没有 Key 时，系统仍会使用确定性计算和文字模板完整运行。

## 推荐演示

- `600519`，近 5 年：观察低风险样本与完整报告呈现；
- `600518`，近 5 年，截止 `2018`：历史回测模式，只使用 2018 年及以前数据观察预警信号；
- `600518`，近 8 年：观察当前财务异常诊断和跨期趋势。

## 开源来源与边界

- 架构参考 RUC-NLPIR/FinSight 的数据采集、分析、图表和报告流水线；
- 财务计算原则参考 AI4Finance-Foundation/FinRobot 的确定性计算与来源追踪设计；
- 本目录核心代码为重新实现，不直接复制 FinSight 的 GPL-3.0 源码；
- `../references` 中保留原项目及其许可证，仅用于研究与对照。

同级 `../finsight-ruc-custom` 是明确标注的 GPL-3.0 衍生实验副本，不属于本 MIT 仓库，也不应与本项目合并发布。完整说明见 [NOTICE](NOTICE) 与 [开源归属](docs/OPEN_SOURCE_ATTRIBUTION.md)。

本项目仅用于财务研究和风险初筛，不构成审计结论、投资建议或交易依据。

进一步资料见：

- `docs/ARCHITECTURE.md`
- `docs/AUDIT.md`
- `docs/DEMO_SCRIPT.md`
- `docs/INTERVIEW_TALK_TRACK.md`
- `docs/OPEN_SOURCE_ATTRIBUTION.md`
- `SECURITY.md`

## 许可证

本目录源代码采用 [MIT License](LICENSE)。第三方依赖与研究参考项目各自适用其原许可证。公开数据接口与公告数据的使用还应遵守对应服务条款。
