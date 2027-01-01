# 连续先验 Belief：已有资格、真实收益与接线缺口

固定研究主干：b1875be531c4a029773eb858f122fbb5275b58e4。本任务原面板另固定到研究分支 6b10376f5497738146388dbca5a7d4df130cf185。SOURCE_BINDINGS.json 给出完整路径、Git blob、字节数与 SHA256。本次只读取源码及已发表结果；没有导入模型、重算 DP/oracle、生成样本、拟合或调用 HIA。

## 已有数学，不能作为新方法重新发表

仓内 pred_continuous_prior/THEORY_ZH.md 已给出相同的 (当前符号、翻转数、匹配数) 联合充分状态和截断 Beta 积分，而且覆盖 1..8 的整数形状参数。root 新 uniform 推导是其中的特例。独立 path_oracle.py 用多项式积分和显式隐路径，区别于 continuous_count.py 的二项式和与逐步 F64 质量更新。

原 math_qualification_r0 实际 outer/child 均为 0：三种先验、765 个短流案例、73,686 项比较、196,602 个 exact latent-path 权重，最大误差 2.983724378680108e-16，小于预定 2e-12。范围是前缀长度 0..7、独立 future oracle 最长 8，不能改称全部 64 步状态有同样误差保证。

pred_count_kernel 的 BigInt 参考另已完成 96 个短帧、65,520 条隐路径、798,720 项槽比较，以及 1..64 的 512 个标记长帧。该结果明确 actual_hia_parse / actual_hia_vm / actual_native / actual_owner_commit 全为 0。count_step_v1.hia 只推进整数计数，不计算 Beta 权重或归一化后验；其他 Bellman、stopping、旧 Q30 核的 native 成绩不能移植。

因此，不再新建一套重复的小 T 资格实验。优先复用现成源码，补它尚未完成的任务质量和实际 HIA/owner 证据。

## 连续 prior 尚无任务质量结果

原 NEW_SEED_PROTOCOL_DRAFT_R0.json 仍是未执行草案，execution_authorized=false、ready_to_execute=false。它固定 uniform prior、两个已知 Markov 家族、每族 16 个独立镜像对、每流 64 步；没有 last-observation 对照。不能从其理论或 765 项数学资格推导对高 hazard 的实际收益。

已有 pred_fresh_diagnostic_r1 真正实跑的是同一 RegimeBelief schema 的 rho=0 与 rho=1/128，以及知道真实参数的诊断 oracle。它没有 continuous actor，也没有 last actor。256 条流代表 128 个独立镜像对，不能算成 256 个独立样本。

| 家族 | rho=0 全程准确率 | rho=1/128 | 特权 oracle | rho=1/128 隐态 NLL |
|---|---:|---:|---:|---:|
| markov_iid | 0.794189453125 | 0.795166015625 | 0.814697265625 | 0.4471147447329542 |
| markov_high_hazard | 0.740966796875 | 0.74169921875 | 0.790771484375 | 0.5306122809399707 |

高 hazard 的全程准确率差只有 0.000732421875；终点提升并不等同全程提升。旧 12 点 bank 的 F32 概率约为 p=(0.600006,0.75,0.899994)、h=(0,0.020004,0.100006,0.300003)，不是把原 F64 字面网格原样代入另一实现。原 rho=0 同 schema 对照不可冒称旧 numeric base/HCSN 的重跑。rho reset 重抽参数、保留符号；它不是环境 hazard。

## 本任务高 hazard 的基线差距是真实存在的

本任务现有 unique-panel RESULT 是明确标记的逻辑投影，不能覆盖原始、v2、v3、v5 真实失败。它的 1,536 条冻结历史供 HCSN 和 EWMA 两个字段共享，所以 3,072 是两个字段的历史评价数；3,076 heads 还含四个探针，不是更多独立数据。

在本任务 markov_high_hazard 的同 256 条保存记录上：

| 固定方法 | 正确数 |
|---|---:|
| HCSN parent | 186 |
| EWMA parent | 188 |
| 两个 nonnegative residual 新字段 | 各 180 |
| 同历史 unknown_bayes | 186 |
| last-observation | 202 |
| known_process_bayes | 202 |

两个新字段原 +5/−2 pp 全族门仍失败。last 与 oracle 的相同总数不证明逐行相同，更不证明 last 为真实过程 Bayes 最优。这里只读取保存汇总，没有重新评价或用这些行选择新 prior、seed、字段、阈值。

## 2×48 接线存在四个具体缺口

1. **时长。** continuous_count.py 明确 MAX_HORIZON=64。本任务 static_long_shift 为 128，double_switch 为 96；不能截断、滑窗或从中间重新 initial 后声称原 1,536 历史全量完成。
2. **坐标。** 旧 48 维是原 24 个四状态一次/三次奇特征，加按 p 外/h 内、每格 plus/minus 排列的 12×2 联合后验。连续 count 在 64 步有 8,320 个质量槽，其 summary 只有符号边际、参数均值与协方差；它不是旧 24 个假设格。
3. **字段资格。** 原字段在原 354 行、原 μ、两行绝对 RMS L1≤4、非负 q 残差及原 F32 字节下资格。改变 q 的语义或尺度后，不能自动继承原读出包络、数据预算或旧源身份。保留形状 2×48 不代表保留特征合同。
4. **原生范围。** HIA count 源还未实际资格，且其整数计数没有 Beta readout、归一化、owner provenance、当前性或 cold continuation。Python state 验证不替代这些接线。

旧 parent 后 24 列全零，因此同一已保存 old24 下 parent 分数可以保持；这不让新增状态变成纯权重编辑。原双 F64 点积再相减、F32 字段、plus/minus、最后真实观察后的 q 时点必须继续明确，不能暗换为合并权重或终端额外 hazard 更新。

## 下一单位：先回答 posterior 是否有用

新实验复用原 continuous_count.py、两件原 RegimeBelief NPZ 和既有生成律，固定原草案的两族 ×16 独立镜像对 ×2 mirrors ×64 步。加入预先固定 last-observation；特权 oracle 仍只作诊断。连续 prior 与 rho actor 都只接收本步观察和自身状态，首步不转移；下一观察分数在观察前，当前隐态分数在观察后。主要比较固定为 continuous 对 rho=1/128 的逐族全程 latent NLL，保留 rho=0、终点/全程准确率、Brier、实际成本与全部失败。

该单位不读旧 1,536 行做调优，不改旧字段，不做 marginal-lift，不重跑 765 数学资格，不把 64 步实际 F64 结果称作全域 exact 证书，也不证明市场收益或 NDU。32 个独立 seed 对只支持预定描述性比较，不能用镜像或时间步增加样本数。

后续如 posterior 真有改善，再另行冻结 2×48 接线消融：原离散 joint、离散边际的 uniform lift、连续边际的同一 lift，可分开检验“移除参数-符号关联读出”和“换 prior”两种因素。lift 是每格 P(sign)/12，明确丢弃参数关联，不冒称 12 参数联合后验。需要保留完整连续参数关联时，须定义新的固定 coarsening/feature map、重审数值与预算；不会从范数猜语义或直接 reshape。

本审查未执行上述下一单位。源码、环境/资源、seed 碰撞范围、独审、唯一 owner 与真实终态须分别取得。