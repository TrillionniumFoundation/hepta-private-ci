# 真实 21-role 模型与 E96 / E80 的变更范围

## 1. 已核对象

MODEL_INPUTS.json 的 original_identity/layout 包含21个角色：18个参数张量与3个 buffer，共14,983个 binary64 字。它是 retained digit 机制：输入128维（64个被观测像素与64个 mask），encoder表示16维，token字母表10，图像64维；不能写成已接通文字、音频、图像、视频 backend 的全模态模型。该具体快照为7103/k4；三种子原输入身份来自原 SOURCE_BINDINGS.json，不将7103哈希套到另两 seed。

| 模块 | named_parameters 中名称与形状 | 作用 |
| --- | --- | --- |
| encoder | theta.encoder__0__weight [32,128] / bias [32]；theta.encoder__2__weight [16,32] / bias [16] | masked input → h；两层间及末层后 tanh |
| 初始 text head | theta.text_head__weight [10,16] / bias [10] | 初始 token logits |
| 初始 image head | theta.image_head__weight [64,16] / bias [64] | 初始 image logits |
| text refiner | theta.text_refiner__0__weight [32,90] / bias [32]；theta.text_refiner__2__weight [10,32] / bias [10] | context90 → text 增量 |
| image refiner | theta.image_refiner__0__weight [32,90] / bias [32]；theta.image_refiner__2__weight [64,32] / bias [64] | context90 → image 增量 |
| actor | alpha [96,3]；beta [3] | standardized feature96 → STOP/T/I |
| buffers | mean [96]；scale [96]；costs [320] | 坐标及路径 MAC；不作为训练块 |

全名、shape和来源 SHA 存 PARAMETER_MAP.json。这不是重新加载 NPZ 的测量。当前源码无 continuation 参数/critic。增加一个未被真实控制或输出消费的 critic 参数不会改变实际 NDU；让 critic 改动作则是新增接口，须另证政策/误差桥并计新增计算成本。

## 2. E96 先行，E80 为下一阶

E96 的有序向量为 [theta.image_refiner__2__bias 的64字, theta.image_refiner__0__bias 的32字]。原 STEP600 基线不变，旧块半径 r=1/16，新块独立半径ρ须在未来候选阶段预声明；仅投影诊断无须选择ρ或形成候选。其余19个角色（含3 buffer）全字节不变。

E80 为 [同旧64字, theta.encoder__2__bias 的16字]。它改变更早的表示和路径概率，接线面更大。两者是独立比较，不能连续更新后仍宣称使用同一原点参考；累计更新必须重新绑定基线与四行。

优先 E96 只依据较小的实现依赖范围，不保证收益更大。同一共享参数作用所有512输入和所有节点；推理时 θ 固定，不逐状态重新训练或拼接互不兼容的参数。

## 3. E96 的逐节点依赖

1. draft = encoder → h → 两个 head，生成 text0_logits、image0_logits、p0、image0；没有 image_refiner，故两端必须相等。
2. ctx0=(h,onehot(token0),image0) 不变；text_refiner(ctx0) 产生 pt，feature0/actor0 不变。
3. ctx_t=(h,onehot(token1),image0) 不变；feature1 使用 pt、used/spent，actor1 不变。之后 image_refiner(ctx_t) 产生可变的 TI 图像，不反馈到先前 actor1。
4. image_refiner(ctx0) 产生可变 image_i，故 ctx_i、feature2/xi、actor2 及 text_refiner(ctx_i) 的 pit 可变。
5. I-stop 与 IT 仍共享返回 image_i；TI 用 image_ti；STOP/T 用 image0。leaf token/route/image_index/MAC 枚举不变。

E96 可且应保留 endpoint_metrics.paired 的完整 frozen_upstream_state_and_leaf_semantics 门：h、text0_logits、image0_logits、feature0/1；p0/pt/actor0/actor1 的 probabilities/counts 和 actor0/1 logits；四个 leaf 语义数组与 images[0] 全字节相等。依赖证明不替代实际核字值，任何不等都保留为失败。

只允许下游 image_i/image_ti、feature2、actor2、pit 及派生 reward/law/means/CE 随候选改变。E96 不需要取消原上游冻结，不能为运行新实验而删掉这项控制。

## 4. E96 的 MAC 与 pixel 恒等式可以保留

令 Q=2^52，p0、a0、a2 以下均指实际整数 counts。两端 p0/pt/a0/a1 全相等时，原 hard_mac_actual.from_tables / live 仍可强制验证
\[
 \Delta M_x=\frac{3200}{Q^3}
       \sum_i p0_i\,a0_{i,I}\,(a2^+_{i,T}-a2^-_{i,T}).
\]
原因是 image_i 后额外选择 T 的路径增量固定3200；pit 仅改变 IT token，IT 各叶 MAC 相同。E96 新 hidden bias 不改变此语义。每行仍要求该窄恒等式等于完整320叶整数律的期望差，不能只核一侧公式。

同样，I 与 IT 共用 image_i，所以 pixel 均值的 actor2/pit 分流抵消。固定上游时
\[
 \Delta E_x[e]=\sum_i\frac{p0_i a0_{i,I}}{Q^2}\Delta e_{I,i}
 +\sum_{ij}\frac{p0_i a0_{i,T}pt_{ij}a1_{ij,I}}{Q^4}\Delta e_{TI,ij}.
\]
这不证明 pixel 非增；新块仍可能使两个图像误差项增加。quality 与 root CE 依赖 token/净reward，不能照搬 pixel 的抵消。物理 MAC 使用真实 q+ 权重，不使用风险倾斜概率。

## 5. E80 必须替换的检查

encoder__2__bias 改 h，因此 tl/il/p0/image0、ctx0/ctx_t、pt、actor0/1、全部 refined outputs 均可变。原 paired 的上游字值等式和 hard_mac_actual 的 p0/pt/a0/a1 相等门已不适用，必须在独立版本中改为明确的参数与派生字段允许集，并保留每端完整有效性检查；不能把整项验证删除。

形状/拓扑保持时，leaf token/route/image_index/MAC 仍可强制相等；Q、合法 masks、320叶和141节点仍逐端核。一般物理均值由完整叶律独立重建。用各端归一物理概率记号，另有
\[
 M=6080+3488\sum_i p0_i a0_{i,T}+5216\sum_i p0_i a0_{i,I}
 +4928\sum_{ij}p0_i a0_{i,T}pt_{ij}a1_{ij,I}
 +3200\sum_i p0_i a0_{i,I}a2_{i,T}.
\]
整数实现各项分母分别 Q²、Q²、Q⁴、Q³。分别算两端再作差，并核等于全叶期望；不得继续只算 I→IT 一项。pit 在 MAC 内消去，但在 quality/CE 内一般不消去。

E80 改 p0/pt；model.features 对概率 sort 后取 top1/gap，跨排名或并列处可能不可微。因此新导数、曲率与步长界须处理整个比较域的排序条件，或明确采用非光滑界；不能将旧 image-only 的局部光滑条件直接挪用。

## 6. E96 仍须改变的具体入口

| 文件/函数 | 当前固定事实 | 独立 E96 版本所需变化 |
| --- | --- | --- |
| bias_edit.BiasEdit | 只复制一个64字参数；其余20角色固定 | 有序两块复制，其他19角色固定；同一次调用前后全21角色；分别记 role-call 与 tensor-copy |
| fit_reference.fit_reference | 只开启一个 bias.requires_grad；source gradients [512,3,64] | 显式两个参数；有序返回64+32；完整恢复所有 flags/.grad 与模型字节 |
| reference_graph.reference_row | 硬核旧参数对象/64维；3次 grad | 改为同图3次、每次返回两个张量；仍计真实新 reverse，不伪称复用旧结果即0成本 |
| proposal_core.RootAggregate | DIM=64；finish 后自动 closest_triangle 和候选形成 | 诊断入口只复用 root 聚合公式，禁止调用该自动形成阶段 |
| exact_cost.anchored_gradient | 64维输出-bias 的锚定成本导数 | 只在一致 hidden 延拓下增加32列；不能拼接不同参考的 AD 成本 |
| backtrack_math / strict_slots / certificate | 64维证明、原 bias words、既有 publication | 新形状/坐标/双半径 schema；旧64证明不自动准入96维 |
| backtrack_runtime.run_trial | 单 CANDIDATE_BIAS.npz；一个 edit | 新两块字值文件与完整 identities；旧运行原件保持；十路径 witness 仍核 |
| backtrack_work / 保存父复核 | 原字节数、复制与梯度费用 | 按实际新增字节/算术/反向调用登记；模型 forward 拓扑不变不代表总实验成本不变 |

原2069是完整 trial 的 role assignment 次数，不是 tensor-copy 次数；两块实现即使保留同样 role-call 数，也必须单列额外复制。不能把新方案标成0新reverse：诊断阶段本身包含新求导；正式推理 θ 固定且没有 reverse。

endpoint_row、row_ops、完整 q+ 编译/叶律、row_metrics 评分、root_acceptance 的跨512 root 混合、五门和 first-feasible 语义原则上沿用；新增入口仍需逐函数确认调用兼容，不能把此表当成已实现的运行闭包。E96 的 paired 与窄 MAC 强制门保留，E80 则需要上述独立替换。

## 7. continuation 的真实接口缺口

当前 alpha/beta 是 actor 参数，不是 continuation。若新 critic 只预测值而不进入 action/输出，其参数对实际端点的 b 全为0；提高预测值不等于提高真实 root。若将 critic 接入菜单或 actor，须定义状态/预算/停止语义键、旧政策残差与误差传播，并确保同一 θ 的可实现政策类。

若新增物理 dense 调用，沿用“selected-path Linear MAC”定义仍须把这些调用计入 leaf MAC；原6080/9568/11296/14496常数和18000预算菜单可能要重新验证。不能既加网络又保持旧费用数值。一般递归 NDU 的 driver/Z/比较条件与实际21-role entropic端点不是同一已实现对象，本包不声称该桥闭合。
