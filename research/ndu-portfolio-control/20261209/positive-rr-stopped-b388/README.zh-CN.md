# 动态随机 STOP × 正 RR：有限偏差可认证的新 NDU profile

本独立包把原动态 actor/STOP 的活动前谐和偏好接入正 RR 递归估计，得到可执行的纯函数、完整证明和 5,418 个有理数世界的精确资格。它尚未实例化或训练新的 Hepta 神经网络；现有神经资格、训练、历史数据和已封 gate 均未修改。

## 核心变化

每个活动节点先抽一个参数无关的正几何孩子数，再让每个孩子从同一个完整父状态各自采原 actor 动作。STOP 立即成为真实终端；继续动作才进入下一活动节点。STOP 后无收入、无额外 core、无 padding 输出。

因为 STOP 的孩子可直接有逆值 1，三层都使用统一 child upper 1。新递推为

\[
T=\frac{16}{17}\left[1-\prod_{j=1}^{N_L}(1-Z_j)\right],\qquad
N_L=\min(\operatorname{Geom}_{\{1,2,\ldots\}}(16/17),5).
\]

这个有限递归目标的均值与人口 NDU 的差有单侧统一上界；它不是把有限孩子均值直接送入 harmonic 函数。旧固定三次 shared 的范围及 e-process 阈值必须重新登记。

| 新 H=3,L=4 profile | 结果 |
|---|---:|
| RR 根逐样本区间 | `[2048/4913,16/17]` |
| 样本宽度 / 配对差绝对上界 | `2576/4913 ≈ 0.5243232241` |
| `0<=W−E[T_L]<=B0` | `B0=421595730384080672162/5258134965846856032254648025 ≈ 8.0179708798e−8` |
| 单根完整终端硬上界 | 125 |
| 单根活动决策、随机 actor、core 各上界 | 155 |
| 预抽辅助 coin 硬上界 | 124 |
| 单根期望终端范围 | 约 1.062499–1.199460 |
| 单根期望活动决策/core 上界 | 约 3.390864 |
| 四根共享一次 encoder 的原 service tariff 上界 | 52,310 credits；不含 IO/反向/wall time |

正收入是冻结的资格偏好，不代表已经证明算力分配的经济激励合适。生成成本按实际整树记录；单条完整服务路径仍需遵守原 B190、合法 mask 与 STOP reserve。

## 已完成的确定性验证

组件使用两个活动层、L=1、三组 root/low/high actor 概率。每组精确枚举 1,806 个完整随机世界；终端是两个完整 atom，冻结同一外部 `Q=(3/5,2/5)` 同时定义 `g=E_Q[1/(1+k)]=(7/10,4/5)` 和 proper risk。没有 target 泄入动作 law。

| 策略坐标 | 有限 capped 均值 J | 真递归人口 W | W−J |
|---|---:|---:|---:|
| `(1/3,1/4,3/4)` | 0.687694912819 | 0.687933935116 | 0.000239022297 |
| `(2/3,2/5,1/5)` | 0.689161986553 | 0.689441903489 | 0.000279916936 |
| `(1/2,1/2,1/2)` | 0.690084126820 | 0.690339674121 | 0.000255547301 |

这张表是纯有限模型的组件结果，不能当作 Hepta 性能提升或三层 L4 的实测结果。各点都严格验证了：

* 完整 world 概率微分 = 所有真实唯一 actor score = 整 affected-child 替换基线；随机 STOP score 必须存在。
* capped conditional recurrence 与枚举均值完全相等，人口值偏差在证明范围内；有限目标与人口目标的梯度分别保留。
* 固定 child0-until-STOP 路径具有原完整输出 law；逐层 `1/N` 的终端 measure 均值相同。
* 四个独立根的完整 QQ proper-risk 及 actor 导数等于目标 law 的精确 MMD；有限样本 U4 最低可达 `−1/4`。
* 漏 STOP、重复 prefix、仅替换叶却保留自身拓扑、扁平 leaf 平均、动作只在 RR 外采一次、截断尾质量丢失等错误产生不同结果。
* 最大几何纯 callback control 的 125 交付/155 core/155 actor，以及立即 STOP 的 5 交付/0 core/5 actor，均与实际执行图计数一致；不计为神经路径。

## 接入顺序与 API

1. `Profile(horizon=3,cap=4)` 固定偏好、几何概率、包络和 cap；把它连同模型、输入law、目标、核和数值执行方式一并冻结。
2. `draw_potential_geometry(profile,coin)` 在任何 encoder/model 调用之前抽完外生潜在树。`coin(address,trial,1/17)` 必须由独立、可审计的精确整数抽样提供，并保存真实 receipt。强制几何只是排除出科学样本的 control。
3. `grow_actual_tree` 接收完整初值、保图 clone、原 action/STOP `advance`、真实全模态 `deliver` 和 full-state identity。它检查克隆初值、父状态未变、STOP/core 标签、完整实际叶与 receipt。它不输入 target，也不构造 dummy 媒体。
4. 所有实际树交付后，外向积分全 Q 得到各叶 `g` 的包络，再由 `tree_value` 计算完整 RR 根。`tree_value` 支持 exact Fraction；Tensor adapter 需使用显式 constant constructor，并保留正确的混合 score/transport 梯度。
5. `factor_bindings` 登记每个实际 actor/core-H/text/raw-media 因子一次。`whole_tree_score_surrogate` 接受这些唯一因子和在整个 affected child 被替换后算出的 baseline。
6. `first_path` 读取预定 child0-until-STOP 的原路径；四独立根产生四条条件独立原路径。`terminal_weights` 是另一种合法 root measure；不能把全树相关叶当 IID 粒子。

上述 schema 与 identity 检查不能证明真实模型 law、autograd graph 或 RNG 的独立性。实际 adapter 必须另行封版，并做完整原路径 parity、全实际因子/直接 logit 偏导、原生梯度组、target 时序、图保留和失败分母资格。

`advance` 中的地址仅用于独立 RNG 和证据命名。actor/model 不得读取 N、潜在树几何、child index 或整树研究预算；每个孩子必须使用同一原历史条件 law。组件另保留一个辅助 N 泄漏使 RR 恒等式失效的精确反例。

## 目标、梯度与接纳的边界

本包证明理想 exact cap 目标 J 的首阶恒等式及到人口 W 的值偏差。它不从小 value error 推出 uniform gradient error，也不把有限 PRNG 程序的分段常数导数混同理想 law 的 score 梯度。数值拒绝、grad/no_grad 路径差异以及实际 primitive totality 仍需新执行 profile 处理；已封 absorbing-law 包没有被默认导入。

未来若输入揭示前取 identity，则全局目标是 `W_global=E_X W(X)`、效用 `1/W_global`。proper cap 是 `E_X MMD²(P(.|X),Q(.|X))<=rho`。对四根平均配对差 D，有 `ΔW<=E[D]+B_new`，新 null 与下注范围见证明第8节。旧 a733 joint gate 使用旧宽度，不能直接接受本 profile 的 receipt。候选拒绝、预算不足或没有显著改善时保留 incumbent；这类认证不保证找到好步或全局最优。

## 复算

仅标准库、零神经，使用一个尚不存在的输出文件：

```bash
python -B /workspace/scratch/b388dab2e1a1/ndu-positive-rr-stopped-b388/components.py /workspace/scratch/b388dab2e1a1/audit-formal-diagnosis/DYNAMIC_STOP_RR_RECOMPUTED.json
```

新结果应与本包 `COMPONENT_RESULT.json` 逐字节相同。封版时 manifest 将绑定所有源、证明、协议和结果；源码哈希已在组件结果内绑定。详细数学与实施契约见 `PROOF.zh-CN.md`。

## 封前修订记录

本包尚未运行任何新神经实验。封前组件开发中修正了一处 `sum` 的整数零造成 Python `/` 浮点传播的问题，最终 Dual 也明确拒绝浮点输入；并加强 clone 同值及 STOP/forced-STOP 的预检查。初版纯组件曾用独立合成 utility，最终改为同一外部 Q 同时定义 harmonic terminal 与 risk，以使接口语义完整。旧初版结果保留于 seal 外审计目录，不作为最终资格证据。所有最终表格来自同一最终全 Fraction 源。
