# Encoder 控制状态约化：已审数学范围

本包逐字保存 `ENCODER_CONTROL_REDUCTION_V1_ZH.md`、原冻结表、Natural 的 24 项独立数学审阅及 ROOT 作者接受记录。状态是 **SOURCE_ONLY**；本次出版不导入候选、不运行模型或数值资格。

## 已接受的结论

在正文限定的有限状态、有限动作及共同风险参数族内，精确受控聚合与非线性 NDU 生成元相容，聚合后的最优 Markov 反馈可提升到原状态空间。近似结论要求统一的动作可行性、终端值、费用和跨类速率误差界，得到正文的 `2 E_encoder` 策略损失界。

时间离散误差针对同一份完整的剩余时间 × 状态反馈表；不能将仅在某条轨迹上抽样得到的动作当作完整表。满足共同误差前提后，正文给出 `min(M, 2 E_encoder + 2 D T d + epsilon)` 的合并界。仅匹配普通条件均值不足以确定非线性 NDU 动力学。

## 原件与审阅关系

`reviews/independent/` 保存完整独立报告、身份读回和原审阅辅助源。`reviews/root/` 是作者接受独立审阅的记录，不被记作第二份独立证明。`basis/continuous/` 保存已发表连续时间基础稿及其既有独审、接受记录的逐字副本。

原 `SOURCE_FREEZE_V1.json` 的“等待审阅”字段属于冻结时历史，保持不变；后续接受由独立报告和 ROOT 门补充。六包出版总清单与跨包原件定位见相邻 `continuation_moment_residual_v1/PUBLICATION_MANIFEST_V1.json` 和 `SIX_PACKAGE_REFERENCE_MAP_V1.json`。

## 尚未建立的事实

真实自然输入的充分状态、统一 encoder 误差参数及转移核仍未识别。本文不把 first-passage/reset 条件、一般状态 PDE 的可取得性或全网络误差当作已解决，也不声称质量提升、数值资格通过或全局神经网络最优。原实验、负结果和未知费用保持各自原状态。
