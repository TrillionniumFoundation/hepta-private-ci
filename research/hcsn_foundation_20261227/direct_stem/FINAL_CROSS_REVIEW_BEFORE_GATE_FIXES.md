# HIA renewal 与 session v1.1 最后只读交叉审阅

日期：2026-12-27。审阅者：editing_literature。

## 结论

除根任务已经定位并安排修复的两项兼容/验收问题外，未发现额外影响本轮限定范围交付的实质问题。没有修改 main、权重、协议或被审源码；没有新增模型、native 或单元测试运行。下述数字核对来自已保存结果、源码和远端文件元数据。

## HIA renewal：支持交付的范围

- README 与实际 Core 一致：原生范围仅为两状态仿射更新，b 与 ready 均使用旧状态；矩阵、RMS、通道/指数/time、gate、head 和整网仍在外部。没有与三状态 MovingImplicit 混同。
- Core 的组件区间、行和、收缩上界和 checked arithmetic 顺序支持给定整数域内无溢出及 `[0,Q]^2` 不变性。源特定 `g=.75*.25*Hit*integral` 支持 `db+g<=323/332<122/125`、`da<=40/41<122/125`；`3.5/Q/(1-122/125)` 的误差界适用于相同实数物理系数序列，不包含任意外部准备误差。
- Float32 准备显式选择 `preparation=float32` 才允许 `2^-23` 原始行和预算，之后仍只有 floor，所有精确整数 guards 必须通过。已保存一次 `2.9802322387695312e-8` overshoot 的原失败、原源码和修复说明。没有把有限 Float32 比较扩大为完整 F32 网络误差定理。
- 实际检查了 268 条保存的四路观察：256 returned、12 trapped，四路 status/values 全部相同。从已保存 6144 个状态步重新汇总的误差为 `1.3383468335792514e-6`、`1.274517831273414e-6`，RK4 差为 `2.6225910332300373e-11`，与 QUALIFICATION 完全一致。轨迹、measurement、ELF、profile、初次失败源码的 SHA256 均匹配对应回执。
- proof 的边界表达正确：Core admission 是已安装检查器的准入；encoding check 是同一实现的重发射一致性。原始回执明确不证明独立 Core-to-machine refinement、whole-language soundness 或 owner/execution authority。baseline 与 candidate 相同、outcome=unchanged，没有性能提升证据。

因此可交付“有界 Q24 两状态原生转移组件、有限等价验证及注明假设的量化误差论证”。不能交付“整网 HIA 原生化、通用原生精化定理、语义 foundation 或硬件吞吐提升”。

## Session v1.1：支持交付的范围

直接读取 Pocket4 `local_session_v1/run_cpu_v1_1` 的三阶段 JSON、总回执和测试日志，并查询 durable job `1a2b8aafa15-49c7-776`：状态 succeeded、exit_code=0、完整持久输出。三 PID 为 2723312 / 2723408 / 2723495，均记录 optimize_flag=0。

- 代码使用 dtype、shape 与 C-order `tobytes` 比较；signed-zero、dtype 和真实 `-O` 子进程拒绝在已保存的 11/11 日志中通过。
- 后缀 hidden、七 heads、终端 b/ready 共 10 类结果均记录 exact_bytes=true，max_abs=0。已核对比较实现、记录和真实远端 raw/snapshot 文件摘要；本轮没有重新执行模型，也没有声称做了另一次 raw 数组推理。
- 实际远端文件摘要与回执匹配：baseline `b0eb5504…ca2dda2`；prefix `e40eaf86…7d61932`；resumed `038a6c1b…bfab5628`；snapshot `3330ae93…463a54e`。远端 replay 源 SHA256 为 `95267b12…0e7db6b`，与三阶段 source pins 一致。
- 10 类身份/游标拒绝和禁止覆盖通过。snapshot 的严格 F32 `[24,1,1024]`、有限 `[0,1]` 状态、精确成员/metadata、bounded header、非覆盖发布和 expected binding 与研究本地恢复目标一致。
- 文档正确区分本地身份匹配与生产 owner/fencing；generation 只是与预期值相等，调用者必须从实际模型/head 回执建立可信 binding。`x86_64:cpu` 未冒充跨机硬件指纹。未主张编辑后 head、多档重启、GPU/跨 profile、长期会话或语义记忆质量。

因此 v1.1 可作为“同一 Pocket4、同一 CPU profile、未编辑 0.1B、固定 3+4 事件跨进程严格字节续算”的历史证据交付。

## 已由根任务定位、正在修复的两项

1. session v1.1 绑定 frozen reporting-v1 source pins，与新发布 reporting-v2 主分支不兼容；根任务已指派 v1.2 固定新 pins 重跑同一输入，保留旧证据。v1.1 历史结果不因此失效，但不能作为新主分支开箱复现入口。
2. HIA qualification/compare_upstream 的 assert 可被优化模式禁用；原生入口 guards 本身已有显式异常，不受影响。根任务已指派显式验收、optimize=0 记录、`-O` 拒绝和独立 `--output`，保留已完成回执及原 Core/ELF。

这两项的最终新版本回执由对应实现代理及根任务验收，本审阅不提前宣称它们已经闭合。其余已述交付边界与证据相符。机器可读的已有 HIA 结果核对附于 `/dev/shm/hcsn_final_readonly_evidence.json`。
