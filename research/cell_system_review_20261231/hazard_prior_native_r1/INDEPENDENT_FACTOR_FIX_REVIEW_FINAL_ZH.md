# Hazard prior R1：观察因子修正的独立静审

本记录审阅 R1 新源码，不替换原 R0 失败或原静审勘误。没有导入候选、运行 native 或重算资格面板。

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| run_qualification.py | 15512 | e77ecc81c6fa415ff1ad7035e78eaa090e5507e4c8856caa6e58332a6e745426 |
| execute_once.py | 5769 | 4c04a1d446a12f61678a0e1b8fd97e991952b68bdec4363edffd26831df6ebff |
| PROTOCOL_R1.json | 6718 | f623c8953af9b709eb5c2bf2a53cb425182200f58278e96c527f953b987c16ec |

已用标准库只读核验全部 10 个输入的原字节和 SHA，并将两份变更程序与原 R0 归档做完整文本差异比较。另 8 项输入逐字不变，数值容差、资源 limits 字段、原模型、kernel、调用 helper 和 exact count 参考均不变。

## 观察因子与累计证据

新增 native_evidences 在每个 family 开始时清空，且按 λ 分开维护。t=0 从原 seed 槽（合同值 1）开始；t>0 仅乘当前实际输出槽。没有用精确参考证据重置实际乘积，也没有把其他 λ 或另一条观察历史的累积值混入。

factor_exact 在更新 previous_exact 之前取 Z_t/Z_{t−1}；seed 单独对照 1。forecast_before 同样使用尚未更新的前态精确预测。完整实际帧、帧摘要和该 λ 的精确前态都在本次检查完成后更新。因而本次修正与原 kernel 的条件因子写入语义相符。

结果分别保存 observation_factor、exact_observation_factor、factor_relative_error，以及 actual.evidence 的原因子外部累积值。累计值同时与精确历史证据、独立浮点前向的累计证据比较；三条路径没有相互赋值来消除误差。新条件因子检查仍使用原 evidence_relative 门，没有放宽原累计证据检查。

每帧 9 项原连续统计，加 forecast_before 与条件因子，共 11 项；390 帧合计 4290。新增的 390 项包括 384 个观察因子和 6 个 seed 哨兵检查。402 native 调用、384 个实际前帧边、849420 槽、390 责任、384 score 和 384 Q24 误差检查保持原协议含义。

## 外围及实际终态范围

execute_once 在启动 fresh -I -S -B 子进程前核验所有协议输入，子进程执行后再核验。原 stdout/stderr 保留并 fsync；成功需要子进程 0、输入未变和对应 R1 RESULT。归档采用 create-only，逐成员读回校验 SHA 和 CRC，随后 fsync 完整 ZIP 与其目录。

ENVELOPE_TERMINAL_R1.json 在 ZIP 闭合后才生成，不属于该 ZIP 内部成员。因此实际验收还需单独收取最后 terminal 和 provider 的真实退出状态；ZIP 内较早生成的 EXECUTION.accepted 不能替代最终终态。计时字段也必须按各自截点解释。

所读冻结封套明确检查的是全部 payload 不超过 32 MiB，没有单独的 ZIP 文件实际长度检查。根代理决定保持 R1 精确封套不变，由原 provider profile 执行 artifact 预算，并在独立验收时再次要求原 ZIP 实际长度不超过 32 MiB、ENVELOPE_TERMINAL 完整，以及 provider stopped 且 exit 0。这是封套之外的明确验收条件，不声称原程序已有该长度门；payload 与 ZIP 大小也不互相代替。若任一原件或终态条件未取得，不能记为资格通过。

本次未发现观察因子修正的数学或前后态索引阻断。仍需新冻结封套与原始实际终态取得独立运行资格；原 R0 的 7 次正常 native 返回及任务 exit 1 成本继续单独记录。
