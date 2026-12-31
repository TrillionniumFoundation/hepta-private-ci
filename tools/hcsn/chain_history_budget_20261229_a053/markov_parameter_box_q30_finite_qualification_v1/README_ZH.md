# 参数盒 Markov Q30：固定有限功能资格 V1

本目录保存一个实际完成的有限资格运行及其冻结来源。真实工具、监督器和唯一子进程均退出 0；没有自动重试，没有运行旧 V1 面板。原始 JSONL 为 93,569 B，可直接逐字保存，无需分片。

## 阅读顺序

1. `preparation/markov_parameter_box_q30_v1.py` 与 `preparation/PARAMETER_BOX_PROOF_AND_SCOPE_V1_ZH.md`：32 B MIB1 参数盒状态、包含归纳、整数范围和外部前提。
2. `preparation/BOX_INPUTS_V1.json`、`box_reference_v1.py`、`qualify_markov_box_v1.py`、`RUN_PLAN_V1.json`：冻结输入、独立精确参考、资格器与资源合同。
3. `execution_originals/EXECUTION_TERMINAL.original.json` 和 `first_run/RESULT.json`、`FINAL_EVENT.json`：真实退出与 owned 回收；`first_run/child/` 包含全部原始数值与拒绝结果。
4. `postrun/READ_ONLY_SUMMARY_V1_ZH.md` 与同名 JSON：只读取已有数值的宽度、方向与风险解读。
5. `root_review/`：Root 独立的 1,894 项原件核对与原脚本，不是另一次数值运行。

准备文件内的 `SOURCE_ONLY` 或 `NOT_AUTHORIZED_TO_EXECUTE_YET` 是冻结时状态，原字节予以保留；后续批准与实际结果在独立原件中。不得据这些历史标签抹掉真实运行，也不得把后来结果倒填回原冻结文件。

## 实际范围

16 条轨迹、116 次更新、228 次真后验包含、456 次两个同信息集基线的条件风险比较；20 条保留的 V1 状态逐字投影、116 次独立 codec 检查、6 个 ratio 边界、52 个预期拒绝。独立参考使用联合权重递推、中心化符号区间乘法、odds Bayes 和直接 Fraction 取整。

实际方向为正 38、负 41（含平局）、回退 37。原有限轨迹中的 14 个严格跨中点步骤全部回退。所有输出均来自该固定输入集合；有限风险谓词不等于实测模型准确率。

实际资源为一 CPU、child 512 MiB RLIMIT_AS、CPU 30/35 秒、wall 45 秒；监督器 wall 60 秒、外层观察 90 秒。父进程另有 128 MiB 地址空间限额，不能把二者称为整体 cgroup 配额。原直接子进程已收割、组空、无残留或信号清理。

真实参数预先被盒覆盖、恢复状态包含真实后验，仍是明示前提。loads 只验证格式。无标签参数校准、Owner 接线、原生服务和 B05 均未由本目录取得资格；固定参数 logit 收缩界也没有继承给参数盒。

## 持久原件与验证

完整原运行包 `Markov_Parameter_Box_Q30_First_Actual_Finite_Qualification_V1.zip`：44 成员、93,620 B，SHA-256 `61d1ea14f764e680552c089db69bec8ca51abc6256d235b66e8486521080fc0e`。Library ID：`libfile_fde3_f-36b6b8849b408191b979caaddce922e8_8da960a3c0b48191a74898256d846263`。

发布清单 `PUBLICATION_MANIFEST_V1.json` 逐文件记录精确长度和 SHA。`verify_publication_v1.py` 只验证这些保存字节，不导入候选、参考或资格器，不启动子进程。它可用于源发布回读。

本目录不授权重放旧运行身份。原 argv、创建独占输出和失败保存规则保持原样；任何新的数值运行应有独立、事先审阅的输入与身份。
