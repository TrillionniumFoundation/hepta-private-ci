# 最新主分支研究增量与 HCSN 源码恢复

日期：2026-12-21（America/New_York）。固定审计主分支6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f，已将完整报告、原字来源、独立复核和源码恢复工具发布于本目录。

## 主要发现

完整根树对比表明，95db28a以来63个提交只改变research和tools子树；codex-rs保持原身份。完整递归树覆盖530个research与103个tools新增/变化blob。Root保存并核验24份全文来源；HCSN另保存38份原字快照。目录覆盖与逐行审阅范围分别记录。

真实4,324参数MLP的BP在新64环境上有正平均收益，但各law仍有25个负根，尾部损失增加，同时置信界没有确认总体改善。固定表示READ49编辑的新64根指标与父模型相同。HCSN的逐样本可达目标和共享系数实现也存在明确差距；实际负方向编辑改善fit CE，却降低开发指标。原生reverse在既有同轨迹比较中最快。结果支持按子问题组合解析编辑和表示学习，尚不支持普遍替代BP或训练总成本优势。

审计同时找到HCSN冻结协议的源码版本缺口：主分支默认training_common.rs与v3/v4协议不符。已从固定原始归档找回准确5014B版本，提供新目录恢复程序，保持原协议与原实验结果。12项源码pin与写入后读回通过，错误目标目录和版本组合明确拒绝。

## 可直接阅读的交付

- [完整中文审计与全部数值](package/README.md)。
- [独立复核与两项已落实修订](package/INDEPENDENT_REVIEW_ZH.md)。
- [HCSN源码、数学与成本审计](package/hcsn/AUDIT_ZH.md)。
- [冻结源码恢复说明与程序](package/hcsn_recovery/README.md)。
- [完整来源清单](package/SOURCE_MANIFEST.json)与[范围、链接记录](package/LINK_CHECK.json)。

固定包内131个文件保持原字及模式；原HCSN审计51文件与恢复37文件全部原样嵌入。封包的科学来源内容未被重写。原文快照的24处上游附件链接没有全部收录，其范围已逐项记录；交付入口链接均完整。

## 原始包与独立检查

- [完整原始封包](latest-main-6fb41fd-audit-v1.tar.gz)：615,004B，SHA256 76f619ce0d0f9d09986b3b2aeb777d38e733d170056e6bf122b4c3eea48312ce。
- [原交付收据](delivery-receipt.json)。
- [Root独立字节与原包核对](ROOT_INDEPENDENT_CHECK.json)。
- [main端131文件、62项固定Git blob核验](ROOT_REMOTE_EXTRACTION_CHECK.json)。
- [只读验证器](package/verify_package.py)在完整package目录检查文件身份，不执行模型或恢复。

本次读取、源码恢复和封包没有重新执行这些科学实验。它关闭的是新增结果审阅、计价与冻结源码布局缺口；新的质量改进、多代实际安装和foundation model规模证据仍各有独立验收条件。
