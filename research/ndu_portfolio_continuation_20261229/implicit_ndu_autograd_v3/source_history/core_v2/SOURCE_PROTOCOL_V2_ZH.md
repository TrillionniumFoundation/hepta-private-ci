# 可微联合矩 NDU 算子：源码候选 V2

## 固定数学接口

本候选实现已独立审阅并发布的 ndu_training_gradient_v1 中单步导数。输入为同一联合后继分布的 continuation 向量 y、有限 logits 与标量 rate；p=softmax(logits)。Profile 在一次 forward/backward 间固定，不对其求导。令
m=sum_i p_i y_i，v=sum_i p_i(y_i-m)^2，s=sqrt(1+v/Delta)，
H(u)=(1+Delta*rho)u+Delta*lambda*logcosh(u)，
H(U)=m-beta*Delta*(s-1)+Delta*rate。

D=1+Delta*rho+Delta*lambda*tanh(U)；
dU/dy_i=p_i[1-beta*(y_i-m)/s]/D；
B_i=[y_i-beta*(y_i-m)^2/(2s)]/D；
dU/dlogit_i=p_i[B_i-sum_j p_j B_j]；
dU/drate=Delta/D。
logit 梯度保持概率归一化的切空间约束。将依赖参数的 p 固定，会遗漏合法梯度项。

## 本实现边界

仅 CPU float64、1–64 联合原子、一次标量输出与一阶导数。数学 profile 满足 rho>lambda>=0、beta*M<=1、y∈[-M,0]、rate∈[-R,0]。实现取保守充分条件 R<=(rho-lambda)M 保证同一不变盒，并固定有限操作域 Delta∈[0.001,4]、M∈[0.001,4]、rho<=1、rho-lambda>=1e-6、logits绝对值<=32。此实现域不是对一般理论适用域的修改。

forward 使用稳定 logcosh 与固定 80 次二分；残差门为 2e-12。该残差是数值诊断，不是向外舍入区间或梯度误差定理。backward 由隐式公式计算，不对二分分支求导。通过 once_differentiable 明确拒绝二阶自动微分；硬 argmax、动作集合变化、encoder 分区变化和参数相关样本抽取不由该类自动解决。

Trace 记录每次 forward/backward 的尝试、成功/失败、二分迭代及残差，最多4096条。这些是标量算子诊断，不是 owner 资源账本、native W 或模型调用数。没有训练、原生求解或模型调用因源码冻结而发生。

## 待执行的资格要求

先由独立审阅核对导数、共享参数直接项、支持域和错误行为，再冻结独立 Decimal 参考与完整资格源码。参考必须直接重算完整隐式目标，禁止调用候选 backward 构造“参考”。

资格应同时覆盖：不同 profile/非均匀概率/常值 continuation；PyTorch gradcheck；独立高精度完整目标中心差分；多步共享参数中 continuation、logits 和 rate 三条链；内容无关图的零内容梯度；遗漏 dp 项的反例；输入越界、精度错误和二阶求导拒绝。门、样例、预算须在科学执行前冻结。全部失败原样保留，无自动试参过门。

通过标量梯度资格仍不意味着真实四模态内容训练已完成。现有 completion 图对内容参数不敏感时导数确为零；后续须建立内容依赖且可验证的质量效用，保留真实模型计算与完整费用，才能检验端到端学习。

## 一手 API 来源

- PyTorch 2.9 Extending PyTorch: https://docs.pytorch.org/docs/2.9/notes/extending.html
- PyTorch 2.9 gradcheck: https://docs.pytorch.org/docs/2.9/generated/torch.autograd.gradcheck.gradcheck.html

仅依据文档核对 Function/apply/save_for_backward/once_differentiable/gradcheck 接口；未复制外部实现代码。

## V1 源审修正

V1 的浮点乘法域门可能接受真实 beta*M>1 或 R>(rho-lambda)M 的参数。V2 用 Fraction.from_float 对实际 binary64 参数作精确有理比较，并对 kappa>=1/1000000 作精确校验；没有改变效用或导数公式。另在返回前检查 upstream 与全部三组导数的乘积有限，溢出记录为 FAILED 并拒绝。V1 原件及独立审阅保留，未执行该候选。资格加入两组舍入域反例与合法 profile 的梯度乘积溢出反例。
