# 财报智评 · FinInsight-CN

输入 A 股代码，获得一份带计算底稿、异常证据和来源记录的财务质量报告。

FinInsight-CN 会在后台采集公开财务数据，统一金额口径，计算跨期指标，执行 14 条异常规则，并归档 HTML 与 A4 PDF。任务页面实时显示每个处理步骤，便于检查数据、规则和报告之间的关系。

![研究工作台](docs/screenshots/01-research-workbench.jpg)

## 工作流程

```mermaid
flowchart LR
    A[A股代码或年报] --> B[财务数据与页码证据]
    B --> C[指标计算]
    C --> D[异常规则]
    D --> E[经营与风险解读]
    E --> F[HTML与PDF报告]
    F --> G[交付质检]
```

财务数字由 Python 计算，异常信号由规则触发。模型负责把已核验的数据写成更连贯的研究文字。核心计算可以独立运行。

## 主要功能

- 获取资产负债表、利润表、现金流量表和财务摘要
- 统一中文金额单位，保存本地缓存
- 计算增长、盈利、现金质量、偿债和营运指标
- 执行 14 条可测试的异常规则
- 从年报与审计报告中提取页码证据
- 实时展示研究任务、处理阶段和活动记录
- 生成 300dpi 图表、HTML 报告和 A4 PDF
- 检查 PDF 页数、图表、文件完整性和交付状态

## 一键启动

Windows 用户双击：

```text
打开财报智评.cmd
```

程序会准备运行环境，启动服务并打开 `http://127.0.0.1:8790`。关闭时双击 `停止财报智评.cmd`。

手工启动：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH="src"
.\.venv\Scripts\python -m fininsight_cn.web
```

## 演示样本

- `600519`，近 5 年：查看稳定经营样本和完整报告
- `600518`，近 5 年，截止 `2018`：回放当时可见的财务信号
- `600518`，近 8 年：查看跨期异常与趋势变化

## 模型配置

复制 `.env.example` 为 `.env`，填写任意 OpenAI 兼容接口的 Key。模型配置为空时，系统使用规则结果和本地文字模板完成报告。

## 测试

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH="src"
python -m pytest -q
```

## 设计来源

产品架构参考 [RUC-NLPIR/FinSight](https://github.com/RUC-NLPIR/FinSight) 的研究流水线，以及 [AI4Finance-Foundation/FinRobot](https://github.com/AI4Finance-Foundation/FinRobot) 的财务计算与来源追踪思路。本仓库的核心代码独立实现，采用 MIT License。

开源归属与许可证说明见 [NOTICE](NOTICE) 和 [开源归属](docs/OPEN_SOURCE_ATTRIBUTION.md)。

## 使用范围

FinInsight-CN 用于财务研究和风险初筛。审计意见、估值和交易决策需要结合正式披露与专业判断。

更多资料：

- [系统架构](docs/ARCHITECTURE.md)
- [审计记录](docs/AUDIT.md)
- [演示脚本](docs/DEMO_SCRIPT.md)
- [面试讲解](docs/INTERVIEW_TALK_TRACK.md)
- [安全说明](SECURITY.md)
