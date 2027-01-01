# HCSN 直接赋权交付索引

日期：2026-12-28。源码、研究报告与权重增量在同一研究分支中保存；PR 为 [#8836](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8836)。

## 报告与执行证据

- [REPORT_ZH.md](REPORT_ZH.md)：三档 CPU 直接赋权、GPU 验证、架构选择、Cell 需求、PFT 与 RSI 的实际闭合范围。
- [LATEST_MAIN_RECHECK_ZH.md](LATEST_MAIN_RECHECK_ZH.md)：main 从 `a09f6a4` 到 `c581a583` 的新增扫描、振荡和 HAR 任务工作；独立补充，不改写旧结果身份。
- [RESULTS_SUMMARY.json](RESULTS_SUMMARY.json) 与 `gpu_v2/`、`hepta_gpu_v4/`：九份原始通过报告。
- [FINAL_REVIEW.json](FINAL_REVIEW.json)：冻结报告和原始结果的一致性审查。
- [EXECUTION_RECEIPTS.json](EXECUTION_RECEIPTS.json)：CPU、GPU、HIA 和源码发布阶段回执。

## 实际权重增量

[Hepta_HCSN_Direct_Weight_Patches_20261228.zip](Hepta_HCSN_Direct_Weight_Patches_20261228.zip) 包含 smoke、0.1B、0.5B、1B 的真实解析补丁、64 对冻结测试 bank、十一角色知识 bank、全部父模型 manifest、复现说明及逐文件摘要。共 28 个文件，686,238 字节。

SHA-256：`a1dc50eb3515d0e5a96411c4f01e7138fbd788c0a25f42d2433e43ccc6a4a985`。

复现命令与加载条件见 [WEIGHT_BUNDLE_README_ZH.md](WEIGHT_BUNDLE_README_ZH.md)。父模型继续复用 Pocket4 的 `/home/alex/hcsn_direct_c7da57679085/models/` 单份完整权重；本包是显式增量，不能脱离匹配父模型单独加载。

父模型完整字节、parent manifest、MEM before-image、补丁数组和 bank digest 均由相应加载器检查。新权重在 CPU 上构造，GPU 只执行评价；没有梯度或优化器步。

## 原始执行归档

完整远端执行包 `Hepta_HCSN_Direct_Edit_Remote_Evidence_20261228_594abcc.zip` 已保留在 Pocket4 本轮任务根目录，并取回到交付工作区，包含 281 个 ZIP 成员、16,345,088 字节。

该原始包 SHA-256：`cda8111fc9ab44ab3326b610a4de1f8cea796d3109eef52157c0ffb73daf1df9`。完整 Library 交付证据包另包含该原始包、组织和分支审计、HIA 原生构建与调用、主分支增量补查、报告及发布回执。历史失败和修复均保留。

## 结果的适用范围

三档各通过 15 项主资格、10 项独立冷恢复和 9 项角色组合资格。角色 bank 每档读回 11/11 条事实，每档调用原生 HIA 132 次；冷恢复和 Python/HIA 两条 GPU 路径逐位一致。

这些是有限数值记忆与指定码本的实机结果。紧凑记忆的回忆误差为零，本轮没有建立稠密主体的质量优势。通用表征、十一角色技能、普通 provider 采用、大模型原生发布与持续 RSI 的独立条件仍见研究报告；源码发布与研究资格不等于生产采用。
