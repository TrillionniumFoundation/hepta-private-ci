# S32 配对纯监督提案对照：事前固定协议

日期：2026-12-19（America/New_York）。协议：`ndu-paired-pure-supervised-s32-v1`。

本协议在不读取正在运行的 S32 科学结果时制定。只新增有限、独立的配对比较，不改原 S32 源、旧结果、双门、数据、初始化或算法参数。“纯监督”修饰 proposal 的训练目标；`supervised_gated` 仍使用共同 NDU CE + content 双门，并非全系统没有 NDU。`supervised_ungated` 不根据门选取，但保留门诊断。

## 1. 固定条件与入口

仅两臂 `supervised_gated`、`supervised_ungated`，每臂四次 proposal，分别和 S32 的 `joint_gated`、`joint_ungated` 比较。保留固定种子/初始化、既存 4×768 encoder embedding、8 train/8 eval、codec、H=2 完整树、μ 和 actual-byte 评估。两臂 `static=False`；共 827,123 个 F32 参数。不得以“两臂总耗时”对“四臂总耗时”宣称速度优势。

新模型以原 S32 模型原样全文作为前缀；旧函数保留，新入口不调用原 NDU proposal。worker/parent 接线由主代理完成。唯一入口：

```python
candidate, proposal = model_api.propose_pure_supervised(
    persistent_candidate, training, out.check, proposal_progress)
```

使用常量 `PURE_SUPERVISED_PROTOCOL`；不要调用 `propose_supervised` 或给新入口传 `factorized`。任何失败都保留，不因结果调整训练集、S32、步长或 gate。

## 2. 每提案固定 32 + 1 步

先从持久 candidate 深复制，执行与冻结 S32 逐操作相同的 32 个缓存 head 监督步。输入和实际 codec feedback 生成 152×16 的缓存位置，目标只用于损失。位置权重为 `[43,7,7,1,…,1]/73`（19 个位置）。损失为 text CE 加三路归一化 MSE 的平均；步长 1/8、四 head 联合 norm cap 1、参数 clip [-4,4]，不改变。

最后一次完整 soft-state 直接监督步替代原 NDU surrogate 步。均匀八个 train 上下文、均匀 73 条 canonical leaves 下，目标为

\[
L_{\rm sup}(\theta)=\frac1{8\cdot73}\sum_{i=1}^{8}\sum_{\ell=1}^{73}
\left[\operatorname{CE}(o_{i\ell,0},y_{i0})
+\frac13\sum_{m=1}^{3}\frac14\operatorname{MSE}(o_{i\ell,m},\bar y_{im})\right].
\]

text CE 仅对参考正文 bytes 和其 EOS 取平均，不监督 EOS 后填充位置；数值目标继续用 image/video 的 v/127.5−1、audio 的 v/32768。完整步不使用 1/(1+CE)、min-quality、fee、指数风险变换或 policy 概率。

可加的最终 payload 损失按严格组合计数重排：每模态 initial payload 的权为 43，每个 first-update payload 的权为 7，每个 second-update payload 的权为 1，整体除以 73。每上下文仅需 76 次 head forward（4 initial + 8 first + 64 second），每模态 19 次；43+2×7+16=73。实数算术下与逐 leaf 固定 μ 目标完全一致，F32 求和顺序不同，不承诺逐位相同。

完整步保留 initial adapter → h0 → first head → 原 soft_feedback → flow → h1 → last head 的 autograd 路径。目标不进入任何状态构造，没有 detach 或冻结 adapter/flow。原 text soft_feedback 使用所有 64 个位置，因此未受直接 CE 标注的 EOS 后位置仍可能获得间接反馈梯度；这不是填充标签。

autograd 接收 adapter/flow/head 的 827,008 个参数。115 个 policy 参数不在目标图上，数学梯度恰好为零；无 policy forward、dummy forward/backward 或 policy optimizer 操作。完整梯度承诺以零 F32 words 记录这两块，并标记 `objective-independent; exact-zero; no-autograd-call`。最后一步仍用步长 1/8、全局 norm cap 1、clip [-4,4]。

从原 policy 全零 W/b 初始化且始终不更新，soft actor 保持均匀。actual tree 仍按原合法动作和 dyadic 取整；实际 rollout 分布并不是均匀 canonical-leaf μ。

## 3. selected、candidate 与双门

selected 为已接受模型；persistent_candidate 为训练轨迹，不因 hold 回滚。每轮梯度源是 previous persistent candidate；32 步后另记录完整监督梯度源 checkpoint SHA。双门比较 proposal 的完整 actual-byte 树与 selected。

gated 臂仅当原 CE gate 和原固定 μ 四模态严格改善 content gate 同时通过时 commit。ungated 臂每次 commit，但计算并保存同样两门诊断。分别记录 `source_candidate_sha256`、`selection_reference_sha256`，不能将 selected SHA 冒充梯度源。proposal 另存 `full_supervised_gradient_source_checkpoint_sha256`；该中间 checkpoint 仅承诺 SHA，不单独落盘。

相同初始化、数据、确定性算子和持续 candidate 规则下，两臂同轮 proposal 应相同；只可能选择不同。hold 不停止积累，每臂最终执行 128 个缓存 head 步及 4 个完整监督步。保持旧双门是实验比较条件；“每个模态均严格改善”不是一般全局 NDU 的必要条件，理论中的质量下界加全局效用建议不在本试验实施。

## 4. 训练/评价隔离和日志含义

所有梯度、监督标签和 gate 选取只用八个 train；模型函数检查 split=train。eval 仅在训练和选择完成后作固定评价，不用于调整 proposal、μ、S32、步长、阈值、轮数或选择最好一轮。不得据输出补 seed/候选、重跑调参。原 bank 绑定、参与者划分和 codec 检查继续保留。缓存生成只接收 embedding/mask，完整步的目标也只进入损失，不能传给 initial/head/advance/soft_feedback。

缓存 head 的 trace 记录每次更新前 loss/norm/scale，第 32 条 loss 是已有 31 次更新时的值；不是 32 步后 loss。完整步 `surrogate_value_f64_bits` 是完整步更新前损失。本次没有实施 target-vs-winner/EOS margin 诊断；不得将可选 margin patch 或理论预期写成已观测结果。

## 5. 必须计入的工作

callback 在相应操作实际完成后递增；失败保存已发生计数，不补齐预计数。完整成功的核对值如下。

| callback key | 单提案 | 八提案 |
|---|---:|---:|
| cache_actual_head_emissions | 64 | 512 |
| cache_actual_byte_decodes | 64 | 512 |
| supervised_local_initial_calls | 8 | 64 |
| supervised_local_flow_advances | 64 | 512 |
| supervised_head_updates | 32 | 256 |
| supervised_head_loss_graphs | 32 | 256 |
| supervised_head_example_predictions | 19,456 | 155,648 |
| supervised_intermediate_checkpoint_bytes_hashed | 3,308,492 | 26,467,936 |
| full_supervised_local_initial_calls | 8 | 64 |
| full_supervised_local_flow_advances | 64 | 512 |
| full_supervised_soft_head_forwards | 608 | 4,864 |
| full_supervised_direct_loss_terms | 608 | 4,864 |
| full_supervised_loss_graphs | 1 | 8 |
| full_supervised_steps_completed | 1 | 8 |

另显式报告 original_ndu_steps_completed=0、full-step policy_forward_calls=0、foundation encoder calls=0。callback 只接受正增量，不为零值调用。head_example_predictions 是样本×head 逻辑次数；缓存单步用两个批处理线性算子，不是 19,456 个 Python head 调用。

保留原评价日程时，两臂共 14 个 batch、112 个 actual trees、8,512 次 tree head/codec decode、1,008 次 tree policy calls、8,176 个 leaf scores。加缓存后，actual serialized head/codec decode 总计 **9,024**，不能只报 8,512。完整监督的 4,864 个 soft head forward 单列，不能冒充 codec 输出或漏报。

初始和八个完整 proposal 共 9 个 checkpoint、29,776,428 bytes。中间 checkpoint 另累计哈希 26,467,936 bytes，不落盘；此外还有源、feature、梯度及 payload 摘要工作，以实际进程时间/RSS反映开销，不声称逻辑计数覆盖每项 CPU 成本。两臂共 8 个 content 比较、2 个 fixed-generator oracle、64 个代表输出。worker/parent 按确切落盘计划核对 245 个 child 文件及其外层文件，不省略新增训练成本。

## 6. 名义预算配对和资源范围

每个新臂与对应 S32 joint 臂均为四提案、每提案 32 个缓存 head 步加 1 个完整状态步。这是名义更新预算配对，不是精确 MAC/CPU/RSS/有效优化强度配平。直接监督步没有 policy、指数 NDU 或 min 运算，可加目标可用 43/7/1 重排。相对原 NDU 完整步，每上下文少 9 次 policy forward，每提案少 72 次，两臂共少 576 次；115 个 policy 参数不参与 backward。必须实测 wall/user CPU/system CPU/ru_maxrss 并记录全部调用和失败。

已知本 bank 最大监督长度 25，缓存单步 head 线性前向为 152×16×(25×257+31,360)=91,893,120 MAC；256 步为 23,524,638,720，不包括 backward、非线性、CE、codec/哈希或完整步。完整监督单图的 608 个 head 输出共有 7,266,816 个 F32 坐标（29,067,264 bytes），仅 head 线性前向为 116,269,056 MAC；八图为 930,152,448。这些是维度核算，不是实测吞吐。

raw output 字节数不是 RSS 上界；autograd、临时 loss、梯度、模型复制、codec 和 Torch allocator 另占内存。本协议不虚构保证完成时间或进程内存上界。worker/parent 在科学运行前冻结其资源封套；固定工作若未完成，保留失败和已耗资源，不缩减 S32 或重试挑好结果。

## 7. 允许的解释

本对照回答：相同新增生成监督和名义更新次数之后，把最后一步从 NDU 改为直接监督会怎样。若 S32 相对旧单步版改善，不能把新增监督的收益归因于 NDU 或速度优势。若 S32 相对本对照改善，也仅建立固定 bank/初始化/日程/指标上的有限差异；不能建立全局神经最优性、自然总体优势、跨模态语义同步或 HIA 必然优势。

若 gated 四次 hold，应报告其候选未通过既定双门，保留所有候选；若 ungated 改善而 gated hold，应如实给实际质量、CE 和约束的关系，不调低门宣称成功。

## 8. 源身份和验证范围

原 model SHA：`bf7da0af53f41aae0b063b1c44ffad5accf4eb0fb196f9d7b1f20dda62d29cbe`。

新 model SHA：`bd2155881fccb74e2a8114c46a3e177a55e819ac786edf474dc74ff5906ec3be`。

新入口与旧入口的缓存 head 更新循环 AST 相同，原文件全文前缀不变；独立离散枚举验证 73 leaf 和 43/7/1 权重。静态验证和预计工作计划见 `validation_and_work_schedule.json`。当前工具环境没有 Torch，本代理没有运行训练或科学作业；Torch import、实际梯度连通、输出 schema、资源完成性由独立 worker 的有限运行验证，AST parse 不是运行通过。
