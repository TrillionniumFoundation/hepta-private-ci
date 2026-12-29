# 固定 tower、真实末端投影与单位化反传

每个模态 m 的实际固定 tower 输出记为 H_m∈R^(T_m×d)，原 attention mask 为 M_m，c_m=Σ_t M_mt>0。共享已有参数 W∈R^(768×d)。本新接口保留原 token 级 Linear、mask mean、L2 normalize 的执行次序；旧 unit embedding 不是带有可恢复计算图的对象。

## 光滑模型与共享参数

在理想实数模型中，定义 h̄_m=Σ_t M_mt H_mt/c_m，q_m=W h̄_m，n_m=||q_m||₂>10⁻¹²，u_m=q_m/n_m。原 NDU common pullback 给出 bar u_m。固定 H、M、c 的导数为

\[
\bar q_m=\frac{\bar u_m-u_m(u_m^\top\bar u_m)}{n_m},\qquad
\bar W=\sum_{m=0}^{3}\bar q_m\bar h_m^\top.
\]

四模态共用同一个 W，故所有模态的权重梯度相加。单位化导数只施加一次，不能先在 NDU seed 上再施加一次。若将来解冻 tower，还需 bar H_mt=(M_mt/c_m)Wᵀ bar q_m；本接口没有执行这条塔内链，不得称全 encoder 参数训练。

norm≤eps 的 clamp 分支不在本版解析域。代码保存原 count/norm/unit 后拒绝 count≤0、norm≤eps、非有限返回或 F32 seed cast 溢出。

## 数值语义

上式描述固定 tower 的光滑实数模型。实际实现使用原 Torch CPU F32 token Linear、F32 pooling、F.normalize，以及该图上的 autograd.grad。F64 NDU cotangent 被显式转换为 F32，原 F64 和实际 F32 全字均保存。

自动微分返回的是所列浮点算子的数值 VJP；没有证明整个 IEEE 程序、F64→F32 rounding、hard codec、tokenizer 或离散 mask 的数学导数。实数恒等式 q=W h̄ 也不允许将 F32 token Linear 后平均擅自换为先平均再 Linear；replay 保持原执行次序并核 hidden/pool 原字。

## 两条执行合同

Live：四次真实 model forward 时除 W 外所有参数冻结，preprojection.requires_grad 必须为 false，hidden/unit.requires_grad 为 true。四个 unit tensor 留在同一进程，一次 autograd.grad 消费它们和同一个 W；retain_graph/create_graph 均 false，没有 optimizer 或 `.grad` 累积。

F/R：F 完整关闭后原 handle 不存在。R 只从 F 的完整原 typed 值取得 W、H、mask，建立四个新的 Linear/pooling 图；所有 hidden、mask、count、raw、norm、unit 必须与 F 原字相同，再消费同一 F64 NDU 点的 seed。完整图恢复标记为 false，新 projection4/pool4/VJP1 各自计数。重建环境/算子/布局使字节变化则拒绝，不替换种子或近似点。

## 原目标与当前资格范围

原 common_pullback 已跨 readout、initial、natural400_input 合并依赖新 embedding 的路径。本接口只接它实际返回的 embedding bar；missing_ambient 不是 encoder 输入方向。原生成器、控制率、风险与费用定义不变；本包不增加监督标签、改 utility coefficient 或使用 N7 反向调目标。

在原 NDU cotangent 真实完整且指向同一 fresh point 的前提下，共享末端 VJP 可交给另行准入的优化器。更新和更新后重新前向仍是另一份明确调用合同，本包不做更新。

作者仅源码静审和 AST。同伴只手核固定 H/mask、norm>eps 的上述公式及 F/R 条件，未执行本包或完整逐源批准。实际模型加载、四模态分支、环境全字、NDU 正常作业、同点重放、资源门必须由 root 后续一次资格取得；当前不填成功值。
