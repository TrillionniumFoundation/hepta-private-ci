# 最终运行事实与文档一致性审查

2026-12-14，只读核对主报告第 2、9、10 节、README、BLOCKERS 与原始 runtime/HIA 回执。本次没有调用或轮询 provider，没有启动科学实验。以下为审查时发现的两项具体错漏；不改原始结果。

## 1. 主报告的训练与 GPU 先后顺序

`REPORT_ZH.md` 第 10 节在叙述 CPU/ROCm 均通过之后写“三参数训练随后按顺序运行”。“随后”与原始时间戳不符：

| 官方任务 | UTC 启动 | UTC 终态 | 原始回执 |
|---|---|---|---|
| 三参数 BP | 12:06:40.141 | 12:07:38.978 | `results/system_identification.cpu.v1.receipt.json` |
| 三参数 LM | 12:11:16.970 | 12:11:33.505 | `results/lm_identification.cpu.v2.receipt.json` |
| ROCm v2 | 12:20:50.118 | 12:21:19.088 | `results/cloud_crosscheck_rocm_v2_receipt.json` |
| 三参数 Box-GN | 12:23:06.642 | 12:23:19.929 | `results/box_gn_identification.cpu.v1.receipt.json` |

应删除“随后”，表达为“三项训练均串行执行，使用一个 CPU 核、一个数值线程和明确内存/时间上限”。串行性与资源限制本身准确；CPU/GPU 数值、质量门限和负 GPU 速度结论无需修改。

## 2. README 漏接两份已完成结果

README 的“连续状态的实际 BP 与前向导数优化”一行仅链接四态首轮结果；该报告末尾只声明后验修复的事前边界，没有链接已完成的固定 128 步结果。应在原失败报告旁补 `learning/SMOOTH_ADAM_REPAIR_RESULT_ZH.md`，继续保留原失败入口。

“首次发放时刻的实际离散伴随”一行只链接公式与冻结合同，应补 `FIRST_EVENT_LEARNING_RESULT_ZH.md`。该文档准确声明自己的独立审核是从原端点、试步与计数重算，没有导入模型或重跑轨迹；不得把另一条尚在进行的独立前向轨迹重放合并为同一审查的既成结果。

未发现其他与指定原件矛盾的运行事实。原 main 全对象读取与限定语义覆盖、补审到 c88fb902 的两文件范围、产品 caller 边界、HIA 整数 scalar ABI/真实 Linux 机器身份/完整 retained measurement、Colab/Kaggle 失败、ROG 降级与 AMD GPU 约慢 2.65 倍，以及没有声称已完成 20 小时，均与本次保留证据一致。

## 落实记录

主代理已删除第 10 节的“随后”，并在 README 同时保留原失败入口、加入固定 128 步修复结果和首次事件实际结果两个链接。两项修正仅涉及时序表述与导航，未改变任何原始科学结果。以上发现按审查发生时的状态保留。
