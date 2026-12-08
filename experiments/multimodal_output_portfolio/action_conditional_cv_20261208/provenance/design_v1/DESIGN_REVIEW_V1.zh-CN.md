# 动作条件控制变量：待根审的实现与人口方案 v1

本方案在完整 media-CV 新 TEST 的负面强固定比较之后提出。它不是原 d78 研究的追加实验，也不把降低动作项方差当作已经证实的性能改善。旧 d78 的 111 个文件将逐字节继承；不使用 coalescer 的有效动作法，先隔离动作控制变量本身。当前只有设计与源代码准备，未派发新科学请求。

## 1. 唯一目标、实际 actor 系数及修正

继续使用原实际 codec/observer 下的 entropic moment 加完整 anchor：`M + 0.05 A`，media-CV 系数仍固定为 1。原七动作策略、global-H score、survivor transport、原文本条件期望、Gaussian media 修正和费用都保留。

对一条实际 TRAIN trajectory，当前 action score 的原系数准确为：

```
F_raw  = canonical_text_RB_risk + 0.05 * supervised_anchor
b      = 本 batch 请求之前冻结的历史 canonical risk 均值
F_used = F_raw - b
Q_raw  = critic 对完整七动作的事前预测
c_used = Q_raw.detach() - b
delta  = sum_legal(p * c_used) - c_used[A] * log_p_A
```

在原完整 loss 上增加 `delta - delta.detach()`。每条 trajectory 对所有实际 stochastic action 节点求和，然后对五条完整 episode 取平均；不能按动作节点数取平均而改变原梯度权重。forced STOP、fixed policy 或无随机动作节点都没有该修正。若系数为零，直接返回原 loss 图，保留原 None/zero 语义。学习 critic 的标签是 `F_raw`，不是已减 baseline 的 `F_used`；只在修正时减同一个旧标量 baseline，避免双重扣除。历史 baseline 仍只提交原 canonical text-RB risks。

critic 输出停止梯度；`model.features(live_state, control) -> model.actor -> log_softmax` 的生成器路径完整保留。修改只在同一 batch 所有实际请求完成后的 replay/训练中发生，不改变部署策略的七动作 law。

## 2. 最小独立 critic 与更新时序

新增独立七输出线性 critic，不复用、不训练原模型的 `critic` 或 `delivery_critic`。输入是执行时允许的完整现有 actor 特征（full_public 下 12,120 维），加上原合法动作 mask 只用于精确求和与标签动作合法性检查；不输入 target、source_id、当前抽到的动作、未来反馈、实际最终效用或未来成本。

固定输入变换为 `tanh(features) / sqrt(feature_width)`，线性层权重和偏置显式全零初始化，不消费全局随机数。共有 `7 * (12,120 + 1) = 84,847` 个 critic 参数。Adam 学习率固定 `1e-3`、betas `(0.9,0.999)`、eps `1e-8`、weight_decay 0；梯度范数上限固定 5。每个完整 batch 只做一次 critic MSE 更新，监督本 batch 实际 stochastic action 所对应的 detached 特征/动作/`F_raw`。无动作节点的 batch 不伪造样本、不作 optimizer step，独立记录已完成 batch 与 critic optimizer step 的两个计数。

时序固定为：

1. 在请求之前冻结模型、历史 risk baseline 和 critic 完整 state；保存同一 batch 的 source/run/version/hash 绑定。
2. 执行五条原真实四模态请求；完整保留所有失败与费用。
3. 显式新 replay 在每个原随机动作之前保存 live features、合法完整 log probabilities、所选动作和冻结 critic 的七个预测；score 清单仍与原 `SampledLearningReplay` 一一对应。复用原读取/账本/RNG/trace 验证 helper，禁止 hooks、monkeypatch 和 actor 输入 detach。
4. 用同一个完整 scalar 分别求 actor 和 generator 梯度，检查全部 finite，再分别 clip 5，执行一次原模型 Adam step（actor `1e-3`，generator `1e-5`）。原两个 model critics 必须逐元素不变。
5. 仅在模型更新后，用当前 batch 已分离的完整监督节点更新独立 critic，供下一 batch 使用。监督过程不得给模型参数留下新梯度或改变模型状态。
6. 完成 baseline/history commit 后，保存严格 checkpoint：模型、原 optimizer、独立 critic、critic optimizer、两个 critic 计数、历史 risk、RNG、完整 source/runtime/run/已完成 prefix 绑定与 None/shape 状态。任何中途失败保留实际失败状态，不产生成功 endpoint，不自动重跑或缩小人口。

零初始 critic 与零历史 baseline 的首个 batch 必须与原 media-CV 图精确嵌入；后续 MSE 更新只来自已经完成的 TRAIN batch。这保证事前性，不保证 critic 估计正确或联合梯度方差下降。

## 3. 首次真实资格：建议 64 请求，0 正式 TEST

固定端点为已注册的全部 4 initial + 全部 8 media-CV trained，保持 registry 顺序，绝不依据新 TEST 选择模型。固定新 namespace `hepta-action-conditional-cv-20261208-456586-v1`。两个 context 为 budget 115/horizon 3/source 0 与 budget 190/horizon 3/source 1；owned seeds 由完整固定 case 字典哈希得到，跨端点共用对应 context 的流键，不为获得动作或非零梯度重采样。

| 资格部分 | 人口 | 新实际请求 | 保存证据 |
| --- | ---: | ---: | --- |
| 原执行→旧 replay/新显式 replay parity | 12 endpoints × 2 contexts | 24 | 96 四模态文件、全部原 core/ledger/RNG、完整 score 清单和逐值重放一致性 |
| 实际 live encoder/actor 的有限动作恒等式 | 同 24 组初始 live 状态，枚举全部合法动作 | 0 额外请求 | 参考原有限动作梯度、精确求和 CV、delta 条件零均值、错误省补回/错误 detach 负控；全 named parameter/None/shape/flags/features/logits 原张量 |
| 四祖先完整两次 joint update | 4 initial × 2 updates × 5 budgets | 40 | 8 模型更新、critic 冻结→事后更新时序、8 同 scalar 分组核对、4 严格双 optimizer/checkpoint round trip |
| 合计 | 完整固定资格人口 | **64** | **256 actual media**；core transition 数按实际完整动作观察 |

有限动作恒等式使用固定七个 action coefficient `(0.5,0.9,1.3,1.7,2.1,1.9,0.7)` 和预声明的非零线性 probe critic，避免全零初始化令负控退化。probe critic 只用于结构资格，不冒充训练 critic 或 codec 价值。其权重由固定解析 index 公式构成，不读任何结果、target 或当前动作。正确恒等式门槛仍为 abs `2e-11` / rel `2e-10`；所有负控的理论差、实测差与分辨 coverage 保留，接近零不改模型/seed。完整 raw 梯度按组保存并释放，保守五形式参数上界仍约 896 MiB，实际 None 可减小；运行前需要原始输出与整包双份空间。预计单 CPU 资格时间为分钟量级，必须用实际回执计时，不先声称能满足某个云超时。

纯边界测试另覆盖合法支持、错误只减不补、事后 critic 泄漏、None 与 zero、零系数精确嵌入、无动作节点和 checkpoint 错误绑定。测试不另造大规模 synthetic 成功率或作为训练收益证据。

## 4. 后续正式研究人口草案（资格后另经根审冻结）

建议新增 8 个 `joint_media_action_cv_anchor` 端点：4 原祖先 × 原两个训练 replicate，32 updates × 5 budgets，继续逐 case 匹配旧 media-CV 的 TRAIN 来源/owned seeds，保留新 run 身份和独立 critic 历史。新增 1,280 TRAIN 请求。critic 初始化、结构和学习率只用本方案，不在旧 TEST 上挑选。

全新 SELECTION/TEST namespaces；模型人口为原 44 + 新 8 = 52。全新 SELECTION 为 `52 × 49 × 8 × 2 = 40,768`；完整冻结 260 个 budget-filtered fixed choices 后，新 TEST 为 `52 × 16 × 4 × 5 × 4 = 66,560`。正式总计 `108,608` 请求，资格额外。预声明首要配对为新 action-CV 对相同祖先/replicate 的旧 media-CV，以及自身 dynamic 对独立 selected-fixed/STOP；text-RB/score/anchor 可列预声明次要比较。全部 52 模型、两 seed、失败、成本和裁剪都保留。

2,000 来源簇配对 bootstrap 的新 seed、完整执行顺序与 namespace 在正式协议中先固定；16 来源条件区间不当作训练 seed 覆盖。新 critic 不影响部署推理，checkpoint 作为独立训练状态保存。若后续接 coalescer，必须新 profile 同时绑定有效动作 law/critic/score，不混在本首轮。

用户要求的 Colab/Kaggle优先保持；与旧端点对比使用完整相同九字段数值 runtime。云若无法提供该 profile，保留资格失败/不可用证据后由唯一 dispatcher 使用已批准 ROG fallback，不跨 runtime 冒称匹配。

## 5. 待根审明确的边界

请审本草案的 64 请求资格、全零线性 critic/每 batch 一次 MSE、`Q_raw-b` 的残差表示和后续 52 模型完整研究人口。源码可以继续准备；在根审与新 source/runtime 资格前不正式 dispatch。本研究不新增全局最优证明，不将单节点零均值恒等式或拟合误差下降等同于全梯度方差/实际 TEST 收益。
