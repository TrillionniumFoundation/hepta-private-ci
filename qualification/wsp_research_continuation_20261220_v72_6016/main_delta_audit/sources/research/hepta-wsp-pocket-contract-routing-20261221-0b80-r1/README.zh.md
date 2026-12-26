# Pocket4 预算合同、最终 PRICE 接线与下一候选研究方案

日期：2026-12-21。本包是只读源码审查、保存标量核对与数学推导。新模型/encoder/tail forward、新校准应用、拟合、梯度更新、权重 patch、生产配置修改和新预算实验均为 0。

## 结论

原 `.005` 单层、`.0025` 全局相对范数限制不是本轮上界实验临时选的数字。它们属于原 Pocket4 resident 的版本化 `PROFILE`，实际训练在每个 PRICE 步和独立 ACT 步之后检查；越界时同时恢复 trainable tensors 与 optimizer state。当前审查到的另一个已安装 `5662989…` release 中，`PROFILE` 和 `norm_report` 的源码与原 `08082d…` 相同。**这证明两个固定源码版本的合同相同，不证明哪个服务此刻正在运行。** 本轮没有刷新 live worker/unit 身份。[模型](bound_sources/model.py)；[原训练](bound_sources/resident_train.py)；[静态核对](output/STATIC_RESULT.json)

这些上界约束 raw PRICE 的有限参数族。最终候选概率还经过 V3 的先验加中心化残差映射；ACT 则在 V3 之前读取 raw PRICE 的统计特征。三个接口分开，才能判断某项编辑究竟改变了哪一个决策。

本轮新增的参数实例推论是：**固定当前 V3 均值/先验，即使系数可在原允许区间内变化，五个类在整个输入概率单纯形上都严格输给 class 3，只剩 class 2/3 未被排除。** 这不是全部输入恒选 class 3，也不是新评分。保存标量的精确有理包围给严格上界 `−2589/500000`。[完整证明](FIXED_V3_SUPPORT_PROOF.zh.md)

因此推荐下一项小实验研究一个明确声明的新矩阵概率读出族，冻结 encoder、W1/W3、ACT 与旧生产配置，直接对已有概率缓存求解和比较同目标梯度更新。它能从数学上解除这五类的固定族屏蔽；是否改善任何数据上的质量仍未知。方案尚未执行，也不冒充原 V3 的合规替代件。[下一候选草案](NEXT_CANDIDATE_PROPOSAL.zh.md)

## 1. 所审工件与证据层级

| 对象 | 身份/边界 |
|---|---|
| 原 candidate | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 原 child adapter | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，9988 B |
| 原 parent | `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6` |
| 原 parent adapter | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`，9572 B |
| 原 candidate manifest | SHA256 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` |
| 原 parent manifest | SHA256 `e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904` |
| 原 job | SHA256 `22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7` |
| 原训练 release | `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223`，源由 job 的 `runtime_sha256` 核定 |
| 补充安装源 | `5662989b3ad20f9f05f3d9aa5995286d64c4b416a55ebb3638fcf772e52b3743`，只比较模型合同，不冒充原训练源/当前进程 |
| 原训练 native bridge | binary SHA `0b1829dcec9cfebbf02c6bd392870a3c6bb9241a69d65e04823276fffff2f0e0`；接口宣称源码 `78fdb0cf…`，本轮未获得其 Rust 内部实现 |

完整原 manifest/job、读取版本与源码在本包中；旧校准评分只是引用保存结果。训练源码的强身份连接不等于当前线上 incumbent 身份。原 candidate 自身仍写 `REQUIRES_INDEPENDENT_FUTURE_EVALUATION`、`automatic_cutover=false`。[原工件](bound_artifacts/candidate.original.private.json)

## 2. 预算到底控制哪些参数

| 块 | 实际可改部分 | 因子限制 | 与输出的关系 |
|---|---|---|---|
| `scorer.1` | 768×768 权重的行 0..3，共3072坐标 | `B[4,2] @ A[2,768]`，有效变化秩至多2 | 改 GELU 前表示，进而改 raw PRICE、raw PRICE 派生 ACT 特征 |
| `scorer.3` | 1×768 共享评分行，共768坐标 | `B[1,1] @ A[1,768]` | 七个 marker 各得一分；不是七类各有一行 W3 |
| `act_head.2` | 两行前64列，共128坐标 | `B[2,1] @ A[1,64]` | 改 ACT/ESCALATE logits，不改 PRICE logits/最终 PRICE 概率 |

三块合计3968有效坐标。encoder、scorer bias、ACT 前层和其余基础参数冻结；mask/rank/profile 变化会被原合同拒绝。[resident model](bound_sources/resident_model.py)

`restore_parent()` 在加载原父适配器后保存父的 effective matrices。对块 \(\ell\)，报告计算

\[
r_\ell=\sqrt{\|W^{eff}_\ell-W^{parent}_\ell\|_F^2/\|W^{parent}_\ell\|_F^2},
\qquad
r_g=\sqrt{\frac{\sum_\ell\|W^{eff}_\ell-W^{parent}_\ell\|_F^2}
{\sum_\ell\|W^{parent}_\ell\|_F^2}}.
\]

分母是各块完整父矩阵的范数；全局总和包含 ACT 块。不是 A/B 因子范数，也不是各层 relative ratio 的平均。比较使用 `r_l<=.005`、`r_g<=.0025`。`full_effective_weight()` 先按 Torch F32 执行 `base+B@A`，然后 widen 到 double 求差与范数；它不是无限精度因子合成。实际 forward 使用未合并 `base(x)+B(Ax)`，因此解析有效矩阵与真实 F32 执行之间仍需要独立数值资格。

原训练两处 `optimizer.step()` 后立即取 `norm_report()`，越界恢复参数与优化器。原 job/profile/objective 还必须精确匹配版本常量。它们是这个训练路径的执行限制；本轮没有放宽、改 mask 或提出生产绕过。[训练检查](bound_sources/resident_train.py)

预测加载器的角色不同：`validate_candidate_artifact` 验 artifact digest/hash，预测还核 profile、训练 receipt、计划与上下文；所审 `resident_predict.py` 未重新调用 `norm_report()`。因此不能把“训练时硬拒绝”扩大成“每次任意加载都会重新证明相对预算”。旧 Rust bridge 接收 Q32 量化后的 baseline squares/deltas；其内部对规范和预算的精确处理尚未由本次源码审查确认。[native接口](sources/native.py)；[预测](bound_sources/resident_predict.py)

此前理想联合上界与预算必要下界继续有效，但只在各自声明图/名义预算中：固定四行、任意四行、全768行松弛不能代替全部 F32 因子准入集合的证明。原552 CPU/NOOP双失败仍保留，不能用本次静审抹掉。

## 3. HeptaRuntime 的事务保护与训练合同不同

本轮另按 Git blob 完整读回 `hepta-runtime@7771c16975141de0769036582182255dce990163` 的四个文件。它们不是前节原训练 bridge。

| Runtime 接口 | 已核语义 | 不能据此宣称的能力 |
|---|---|---|
| 单 tensor exact patch | F32/F16/BF16，1..1024 distinct words，完整源SHA、旧字、dtype/extent/index/finite检查 | 不含 `.005/.0025` 相对范数合同；不自动验证 LoRA 合成 |
| immutable artifact / restore | 受限root、2GiB cap、新 candidate、reverse manifest、恢复原完整SHA | 不执行模型、不推广生产候选 |
| cohort 源码 | ≤32 tensors、总≤1024 words；每成员与整体均接受调用者指定 absolute L2 radius | 不代表当前 live MCP 已暴露 cohort，也不是全父矩阵相对范数 |
| exact norm | 精确有限F32差平方和与精确F64半径平方比较；F16/BF16可精确转F32 | 不重建 LoRA 的 `B@A` 或原 trainer 的 F32 合并语义 |

因此不能笼统写“Runtime没有范数限制”；准确说法是泛型 native 事务与 resident 的版本化模型合同是两层不同的验证。[固定源码与 blob pins](runtime_sources/SOURCE_PINS.json)

已完成的真实9988B子适配器单字 patch/restore 证明了隔离工件的机制资格，0 forward，不证明质量。本轮没有重复该事件，也没有把 native restore 权力当成 resident 配置修改/模型选择权。[已发布轮转](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7771c16975141de0769036582182255dce990163/experiments/weight/pocket4_real_adapter_roundtrip_20261221_0b80/README.md)

## 4. raw PRICE、V3、ACT 与未来筛选的实际接线

```mermaid
flowchart TD
  A["冻结 encoder 与输入"] --> B["W1 / GELU / W3 raw logits"]
  A --> C["pooled 表示"]
  B --> D["raw softmax 与四个统计量"]
  D --> E["V3 中心化概率校准"]
  D --> F["ACT 前层与 ACT adapter"]
  C --> F
  E --> G["PRICE Brier / 同窗口比较"]
  F --> H["ACT 温度 / 研究建议"]
```

`common.forward()` 由 raw softmax 构造 top1、top1-top2、归一化熵和 option_count/255，接在 pooled 表示后交给 ACT；`detach()` 只切断梯度，W1/W3 改动仍会改变这些数值。`resident_predict._prediction_outputs()` 先得到 raw PRICE 和 ACT logits，之后才调用 V3 `apply()`。**单独改 V3 不会反馈到该 ACT 数值输入**。若想让 ACT 判断新校准答案的正确性，需要新监督/接口定义，不能把旧标签直接挪用。[原 common](bound_sources/common.py)；[预测源](bound_sources/resident_predict.py)

V3 的 \(\pi\) 来自同32行标签加1的 Laplace先验，\(\mu\) 是最终 child 在这些行的 raw 概率均值。系数是 Brier 一维二次式的闭式解，截在保证非负截距的区间。它不是只有正温度，也不是 logits 加 log-prior；非均匀概率截距可以改变 argmax。现有 V1 已含 log-probability scale+bias 的256步拟合；V2 已有 prior/raw凸混合的一维闭式解。本轮不把这些旧方案重做为新方法。[V1](bound_sources/resident_price_calibration.py)；[V2](sources/resident_price_calibration_v2.py)；[V3](bound_sources/resident_price_calibration_v3.py)

ACT 的目标是原冻结 parent 的 raw PRICE 答案是否正确：0=ACT/正确，1=ESCALATE/错误。固定温度校准后，研究建议以 parent-correct 概率至少5/6为门；超支持范围/无合格训练时研究建议为 ESCALATE。它不是买卖、Call/Put，也不是新 child 校准答案的 correctness，更不是交易许可。[ACT研究源](bound_sources/resident_action_v2_research.py)

所审未来预测评价按最终 `candidate_probs` 计算 PRICE Brier。原匹配父规则与使用同32行预算校准过的 parent 比较；此外对 uniform、train prior、linear softmax 要求同窗口平均 Brier 改善超过1e-6。它还检查固定时间/缺失窗口、类别变化、bootstrap命中不差及按试次分配的sign证据。ACT研究建议没有作为这些 PRICE 平均收益的替代门。[评价](sources/resident_evaluate.py)；[比较](sources/resident_price_baselines.py)；[筛选](sources/promotion.py)

`NativePorts.predictive_utility` 使用 `instant=-Brier/n` 和按时间间隔衰减的观测，不是成交净收益。原筛选即便通过也停在 `QUALIFIED_AWAITING_CANONICAL_OWNER`，不会交易或自动切换。以上只覆盖所核 resident路径；不概括仓库其他金融 owner 模块。[效用接口](sources/native.py)

## 5. 已有质量结果应怎样保留

| 固定输出 | 原 train32 命中 | 已曝光历史480命中 | 已曝光480 mean Brier |
|---|---:|---:|---:|
| raw child | 1/32 | 28/480 | 0.9841235958579619 |
| 当前冻结 V3 | 9/32 | 193/480 | 0.7955167148973368 |
| 原训练先验 | 9/32 | 193/480 | 0.7951429980276135 |

这些全是此前保存结果。本轮0重新评分；两种校准/先验输出在原512行都选class3，但数学证明只排除其中五类，不能由样本观察推出全域恒定class3。原480上的 V3 Brier 略差于先验，故“比 raw 好”并不满足已有“击败 train prior”的价值条件。480已用于研究，不是新盲测；也没有把 FAILED552 的 parent480 当合格原GPU预测。[保存摘要](bound_artifacts/prior_saved_calibration_summary.json)

## 6. 下一步建议与边界

下一项拟做的仅是概率读出参数实验：原32训练、旧480显式审计、同一矩阵族/同一Brier+正则目标/同一初始化，比较解析块更新与固定步梯度更新，保存所有候选、概率、代价与原字回滚。它无需重新 encoder 或重试552，也不需要放宽原神经层预算。这个新族需要独立版本契约；原 `verify_candidate_fit` 会拒绝伪装成V3的任意系数或矩阵。

该方案能回答“在同一个已经保存的概率表征上，现有一维校准是否过窄，以及解析求解是否能节约拟合成本”。它不能回答更深层状态是否缺失全部必要信息，也不会把常数先验命中、扩大新参数族或通过字节回滚当成模型能力提升。执行前仍须根审完整源/锁定输入/profile/成本。本包只交可审草案，没有启动新事件。
