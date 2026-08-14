# 开源归属与许可证说明

## FinRobot

- 仓库：`AI4Finance-Foundation/FinRobot`
- 许可证：Apache License 2.0
- 借鉴内容：确定性财务计算、估值模块化、来源追踪、多角色分析思路。

## FinSight

- 仓库：`RUC-NLPIR/FinSight`
- 仓库根目录 `LICENSE` 当前为 GPL-3.0；README 中曾出现 Apache-2.0 描述，存在不一致。
- 借鉴内容：数据采集—分析—图表反馈—报告生成的产品架构和视觉呈现思路。
- FinInsight-CN 核心代码为重新实现，不复制 FinSight 源文件；原仓库仅保存在 `../references/FinSight` 中用于研究。

## 本仓库与衍生副本边界

- `fininsight-cn`：独立实现，采用本目录 MIT License；
- `../finsight-ruc-custom`：直接基于 FinSight 的衍生副本，继续适用 GPL-3.0，保留上游 Git 历史、作者与 LICENSE；
- 两个目录不得打包成一个声称全部 MIT 或全部原创的发布物。

## 面试与发布

- 演示和文档中明确说明基于开源项目研究与二次设计；
- 若未来分发、销售或托管服务，应再次核查依赖版本、数据源条款和许可证；
- 本说明不是法律意见。
