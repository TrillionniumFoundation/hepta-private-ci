# 数学与状态合同 V2

## 固定目标

每个原始 row i 有同一批输入 x_i、私有监督标签 y_i、group/sample 元数据和声明的完整公共事件序列。权重为原始整数 row-count；不丢失败 row，不重新抽样，也不把同一 row 按 age 重新命名为独立样本。

原模型一次 forward 得 z_i(theta)。p_i=softmax(z_i)。净终值
Y_i(theta) = -||p_i-onehot(y_i)||^2/4 - c，
其中共同累计 fee c 已冻结、参数无关且仅在这里扣一次。结构门要求 0<=c<=3.5，终值另核 [-4,0]；6 类 quarter-Brier 的数学范围是 [0,1/2]，浮点越界仍拒绝，不 silently clamp。

固定经验 law 下，叶公共节点取该组原始 row 的条件均值。内部公共节点 n 的共同下一 instant 为 (tick, event ordinal)；保持原事件顺序，包括零 tick 事件。令 m_n=sum_c |I_c| V_c / |I_n|，
E_n=exp(gamma*(clock_child-clock_n))，
V_n=Phi_E_n(m_n)，
Phi_E(v)=4Ev/(4-(E-1)v)。

先条件均值，再流；不按私有 duration 分别流后平均。每个共同公共 prefix 内下一 instant 不共同就拒绝。target、group_id、sample_id 不进入公共 key。实际更早已公开的信息必须由数据合同在原边界声明；本实现无法认证 caller 没有漏掉它。不同已公开 prefix 可以有不同后续时刻。

零 tick 时 E=1，值变换为恒等，但事件/ordinal/row membership 仍保留。排序仅使构造确定，不重新排列原事件。没有逐隐藏样本选择 action 的 max，也没有可选 stopping、pending 权限或控制器动作执行。

## 一阶 pullback

对每个内部节点，
a_n = d Phi_E_n(m_n)/d m_n
    = 16E_n / (4-(E_n-1)m_n)^2 > 0。

令 lambda_root=1；沿每条边累加
lambda_child += lambda_parent*a_parent*|I_child|/|I_parent|。
每个 row 在其叶的权重为 lambda_leaf/|I_leaf|。原始 row 完整且每叶取均值，因此
d V_root/d theta = sum_i lambda_i * dY_i/dz_i * dz_i/dtheta。

negative quarter-Brier 的 logits 导数为
-p_ik/2 * ((p_ik-y_ik) - sum_j p_ij*(p_ij-y_ij))。
接口不把这个导数从外部当可信 seed；生产路径让同一 autograd 图从 root 自动传回原 logits、features 和 named parameters。独立 oracle 仅用于验证：fresh clone 一次 forward，加手写两组解析 lambda 和上述 seed，再一次 backward；其工作另记，不能填补原 attempt。

参数仅影响 Y 时，上式没有漏项。若 law/fee/外部 clock 随参数变，或存在其它直接参数项，就必须增加相应总导数；V1 明确拒绝这些声明。fixed_policy=False 也拒绝。布尔声明只是固定研究合同，不证明外部模型实际独立。原 HCSN 内部的参数化 dt/renewal 保留在 dz/dtheta 内，未从图 detach。

单公共叶、共同 law/fee/clock 的特殊情形：
grad J = Phi'_E(mean Y) * mean grad Y。
因此方向与直接负 quarter-Brier 梯度只差一个正标量；该特殊例不能证明 NDU 特有方向优势。多层公共历史中，各叶一般有不同正权重，验证用两个公开组显式核全部叶和所有共享参数梯度。

## 同图与失败状态

NEW -> CAPTURED -> VALUED -> CONSUMED 是唯一成功路径；任一实际操作失败进入 FAILED，首错只记一次。重复调用只能增加有界 rejected-call 记录，不清除 CONSUMED/FAILED 或工作计数。

V2 的 report 对全部 JSON 内容深度分离，input/model_binding 不暴露内部可写别名。case 收尾 summary 如另失败则独立记 cleanup 并标 case 不完整；已有 case 首异常继续传播，无原错时才将观察错误作为首错传播。该 helper 与其故障 stub 只处理元数据，不调用模型或 RNG。

capture 前核参数 .grad 全 None、固定 CPU dtype/profile、完整输入顺序。原 head 临时 hook 必须恰调用一次，原 forward 返回必须是该 hook 得到的同一 logits 对象。图保持在 private 字段中；身份摘要是审计材料，不是替代真实对象/bytes 的授权 token。

后续 value/backward 前复核 named parameter 对象、版本、字节和输入/retained forward；模型不得改变。RNG 观察包括 Python、NumPy、Torch CPU 的完整状态，前后不得变化；失败仍记录后态，不 reset。CPU-only  profile 不使用 CUDA RNG。

finally 移除 hook；模型异常可能只留下 logits 或部分节点，均不以 fresh forward 修补。backward 的 finally 复制实际已生成的 .grad 前缀，原 .grad 不清空。梯度快照失败时保留更早首错并单列 cleanup_error。私有 failure fixture 使用既有 Tensor hook 注入一次确定异常，测试不新增生产异常钩子，也不假定 autograd 调度在异常前已写完哪些参数；逐一比较实际 live .grad 与保存前缀。

完成的浮点 AD 是该固定算子的连续扩展/手写 renewal adjoint 的一阶结果；不是对舍入程序求普通导数，不作二阶或原生 interval 包围保证。hard process kill 无法保证 Python finally 执行；外部 H 必须保留原 prefix/成本，不能把没有 final report 的尝试当成功。

## 手算验证

E=2 的两段 early 事件、终值 -1/-3：
Phi_2((Phi_2(-1)+Phi_2(-3))/2) = -176/57。
同末端分布但没有中间披露：
Phi_4((-1-3)/2) = -16/5。
前者严格较大。这里 gamma=log(2) 是明确合成研究 clock，不称 canonical P=0 的一 tick。真实模型 case 使用 gamma=1/16，但只声明固定研究 profile。

6 类零 logits 的 quarter-Brier 为 5/24；fee=1/4 后为 -11/24。私有 target/group 改变不得改变公共 trie，却改变完整合同摘要。该检查不声称标签无需绑定，恰相反，标签被绑定到固定终值 assessor。
