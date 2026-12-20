# 共享参数桥的独立静态源码审阅

## 读集与状态

本次全文只读审阅：

- neural_ndu_bridge.py：7,453 B，SHA256 bef5d9ee3f2b680a8a2a7dd038e4bfb9ac323137883330545265edb2944434ec。
- test_neural_ndu_bridge.py：8,009 B，SHA256 15b9d7b353e88a681f765f05fd8a79a7f14c6d8e2ab36cda6ec5362fc7280e76。
- 原 recursive_ndu_adjoint.py：8,999 B，SHA256 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71。

没有执行、AST、compile、候选 import、NumPy/Torch 或有限差分。ROOT 尚在补 runner/指标输出；本记录只覆盖以上完整字节，不自动覆盖未来修订或未读 runner。MATH_REVIEW_ZH.md 是先前独立公式推导，此记录补实际源码核对。

## 核心数学与数据映射

原 core 的 influence 减其概率均值，代数上恰为
\(A_i=(x_i-\mu)-\alpha[(x_i-\mu)^2-Var]\)。
raw-weight 导数正确为 \(A_i/(ZD)\)，child 导数正确；原图反向遍历对共享 child 使用 +=，重复边和多父路径均累加。reachable DAG 的检测/求值与 profile 域在原 core 中负责。

新接口按 spec.branches、再按各 branch.children 展平；建图权重切片和返回边梯度使用相同排列。未到达终端/边返回0，原子标量域仍检查。contract_shared_parameters 的两类行均按同一 θ 列排列收缩，未将节点重新独立优化。参数排列在语义上仍是 caller 合同，宽度一致不能自动识别某个 Jacobian 的列置换。

合成 fixture 的 encoder/flow/decoder/policy 24参数 Jacobian 链正确：matrix 对参数与输入的两项都保留；flow、decoder、policy 跨节点复用；terminal reciprocal-MSE 导数保留 decoder 四输出的贡献。二动作 floor 的7/8和三动作的13/16分别符合1−K/16。测试用实际 raw-weight cotangent 走 floor Jacobian，错误链对照使用 q-softmax，确实是不同导数。

DAG alias 测试包括同一 child 在同一 branch 重复出现；零权重测试采用单侧扰动并检查 child 梯度为0，边权重梯度可以非零。这些设计与理论一致。

## 冻结前应明确的有限表示门

**F1：Torch cast 的可表示性。** 当前接口允许 float32 有限非负 raw weights。取 mean profile、children=(0,1)、weights=(2^-149,2^-149)，两个输入权重均可由 float32 表示。binary64 的 raw-weight 梯度为 ±2^147，超出 float32 有限范围。forward 的 new_tensor cast 没有显式 finite gate；可能得到非有限缓存，或由底层转换抛异常。本记录未运行 Torch，不指定其版本的具体异常表现。

建议在回传 dtype/device 的梯度张量构造后显式检查有限性，并把不可表示的 VJP 明确拒绝。真实数学导数不可在该 dtype 表示时，不应承诺所有当前输入域都有可用有限梯度。这项问题不影响 floor 概率较大的当前合成 fixture，却影响所声明的一般接口范围。

**F2：共享收缩的溢出。** 有限 Jacobian 元素与有限 cotangent 的乘积/最终和仍可能非有限。当前 fsum 之后没有 finite 检查；乘积可先溢出，即使最后取消可能有限。建议把非有限结果/溢出明确拒绝，而不把简单 fsum 描述为全面缩放点积算法。无需为本次小诊断实现全范围重标度点积，但应避免把 Inf 当有效参数梯度返回。

## 已正确限定与仍未覆盖的语义

源码明确 profiles 固定，learned profiles、quantizers、sampling、topology changes 和 higher-order derivative 不在 API 内。Torch backward 已使用 once_differentiable，符合只提供一阶 VJP 的约定；没有安装/实际运行 Torch 时必须保留未执行状态。

原 core 没有 interior running reward 输入，新桥也没有。它连接的是原固定有限 DAG 的 terminal/weight 依赖。一般多层非线性递归不能把各层 running reward 简单搬到 terminal 后宣称等价；也不能把该模块直接称为完整随机连续时间 HJB 训练器。profile/r 若学习需要额外输出及 Jacobian，当前两类桥未提供。

GraphSpec 的完整成员可以包含 unreachable inputs；原 core 仅检查 root 可达部分的 cycles。因此文档中的 DAG 最准确指 root-reachable continuation graph。若要求全保存图无环，需增加对不可达部分的检查；这是未用子图的合同选择，不是本次可达值或 adjoint 错误。列表注解/frozen dataclass 也不自动保证传入的所有容器不可变；调用者必须遵守固定 spec 的合同。

现有测试是三个固定 seed 的24参数合成诊断、floor 链、共享 DAG、零边界和 shape/domain 门。它们不验证真实多模态模型、原115参数 benchmark、学习 profile/r、高阶/动态图、F32整数部署或全局优化。新 runner 和记录的实际数值指标须由 ROOT 正常执行后独立验收。

## 审阅结论

在固定合法拓扑、固定 profile、zero interior reward、全部参数依赖经真实 terminal/weight Jacobian 输入的范围内，核心梯度公式、排列和合成 fixture 链未见错误。F1/F2 是冻结前建议明确修复的有限表示问题；本记录不把未执行源码或尚未修复的一般接口标记为通过运行测试。
