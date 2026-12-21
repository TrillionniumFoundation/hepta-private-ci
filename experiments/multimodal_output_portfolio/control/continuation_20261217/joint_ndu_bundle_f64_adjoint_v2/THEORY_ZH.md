# 固定 F32 前向、全参数 F64 伴随：可执行 v2 的语义与验收

## 1. 本次修复的事实起点

原 joint v1 在同一个已验收的 d0827d… 半步点完整运行，但功能结论为失败。ROOT 对全部原件独立接收：216 项方向比较中 13 项失败，全部是 policy_b[0]−policy_b[1]；resource 八个 context 全部出现，NDU 出现在 1、3、5、6、7。其余方向、960 个 raw-actor 坐标比较、24 个原值比较以及 channel/alias 记录没有 false。原 16 个 FORWARD.bin 共 58,365,696 B 已完整读取。这些事实分别绑定原 manifest 1c943055d8fb5d80fa7f149295a777127c8656a9、独立 RESULT 32722d460ce411e578d3f9c0005643994b941749 和失败清单 04f96d68efb6ef40f2a5ac5594147e52d470a140。

原源码的完整参数梯度是 F32。saved_forward_tangent.py 在投影时已经把两偏置词各自转为 Python float，再相减；因此只把最后减法改成 double 不会恢复先前丢失的信息。原记录没有保存每次 policy_b 的五个原始梯度词，只有完整块散列和固定投影，不能由 hash 反推五个数，也不能据 13 项模式唯一断定“全部误差只发生于最后 cast”。原 F32 反馈边界、tanh/softmax backward、共享入边累加以及最终参数存储都可能贡献有限精度误差。本次保留这种因果不确定性，不重写原失败结论。

有一个不依赖本数据的表示能力反例。令理想偏置导数 g0=2^-6+2^-31，g1=2^-6。在 2^-6 处 F32 ulp 为 2^-29，增量仅四分之一 ulp，因此两词 ties-to-even 导出后均为 2^-6。导出词的差为零，真实差为 2^-31，而原比较门为 2^-32+2^-10·2^-31=2^-32+2^-41，小于误差。即使导出前的导数完全准确，也不能一般保证最终两个 F32 词的差满足该门。这个例子证明表示层的限制，不证明这就是实际 13 项的唯一原因。

## 2. 明确改变导数实现，不改变实际点或原数值门

新代码仍在原半步 d0827d…、原 827123 个 F32 参数、原 16 块排列上工作。checkpoint、四保护块、原 θ0 范数、73 叶树、公开分组、Q32 净收益、profile 和质量阈值都不变。没有 optimizer、新 checkpoint、候选选择或训练臂。该点仍为 79/96 的 partial，不能因为功能验证通过就称共同 θF。

本次原生反向量是一个明确定义的 **F32 primal / F64 adjoint 一阶连续 lift**：

1. 每个神经原语的实际前向仍使用原 F32 权重、F32 输入、F32 linear/tanh/softmax/innovation 运算和相同顺序。
2. 原语前向得到的 F32 值被无损载入 F64 live tensor。下一个神经原语再次取它的原 F32 值计算实际前向；保存的 FORWARD 容器仍使用原 F32/F64 字段与顺序。
3. 另外创建一份全 16 块、同 827123 坐标的 F64 leaf chart，其值恰好等于原 F32 参数表示。所有 custom backward 都向这同一份 chart 返回 F64 cotangent。
4. torch.autograd.grad 确实对全部 chart 参数执行完整 reverse VJP。独立 saved-forward JVP 没有被调用来填充 native 梯度，也没有被拿来替换 native 投影。
5. 每次得到完整 16 块 F64 梯度后才计算原三方向投影。policy_b 的五个 F64 词以及其 F32 导出词另行保存；导出词不作为本次 primary native comparison，也不冒充旧 F32 梯度的重建。

这不是 IEEE 舍入映射的真导数。离散 F32 前向在一般小邻域内为台阶函数；当前 custom Function 只提供固定点上声明的一阶连续局部模型。它不是一个可以任意移动参数、自动继承精确前向的优化器接口，也不支持二阶导数。数学上可把每个原语的固定前向值 y0 与下述 Jacobian J 组合为局部 affine jet y0+Jδ。将这些 jets 沿当前固定图组合，得到本次明确的共同参数一阶模型。

原 216/960/24 菜单和 2^-32+2^-10·max(|native|,|reference|) 门保持原字。原独立 tangent 文件也保持原字；其代数参考使用保存的 F32 中间值以及单独 math.tanh 重建的 policy 系数。新 native 侧在独立代码中计算自己的 F64 policy 系数；双方不交换结果。原文件关于历史 F32 backward 的注释不改变新包在此明确的 F64 native 定义。

## 3. 完整 reverse 的原语定义

线性层在固定原 F32 输入 x0、F32 权重 W0、偏置 b0 处，仍以前向 TF.linear(x0,W0,b0) 给出实际值。连续 lift 的微分定义为
δy=W0δx+δW x0+δb。
因此对输出 cotangent u，反向为 W0ᵀu、u x0ᵀ、u，全部用 F64 计算。F64 shadow 是同一共享参数的坐标载体，不是另一个训练出来的模型。adapter 的四个子块经索引回传到完整 adapter shadow，所有 head/flow/policy 也回到同一排列。protected 块的导数仍可被计算，实际修改始终被禁止。

普通 tanh 的 lift 使用保存的实际 F32 输出 y0，系数为 1−y0²；innovation 加法使用恒等 Jacobian。前向的 h±delta 仍先执行 F32 加法，不能偷偷改成 F64 加法后一次回舍入。head、flow 的独立 JVP 本来就使用这些保存输出系数。

反馈保留原 codec 尺度：音频软输出先乘 32767/32768，其余 numeric mode 使用原 raw；按原 15 个分箱求均值并附常数 1。实际反馈仍是原已保存的 F32 observation；soft−reference 在锚点为零，零偏移显式返回实际原字，包含负零。新 backward 将 downstream F64 cotangent 恒等送入 soft feedback，而不先经 F32 中间 cotangent。reference 和 actual observation 都是 detach 常量，禁止回传。每图仍最多原来的六次完整参数 VJP。

文本 quality 为原实际等号锚点，不新增 text feedback 导数；这不消除 text 动作后的 flow、policy 或非文本 head 的其他导数路径。原 joint_quality=sum(q)/8+min(q)/2 的 represented ties 仍取均匀超梯度；这是一项固定选择，并非声称等于任意方向上的真实方向导数。

## 4. 概率归一化与成对中心化

令实际保存的五个 F32 正数为 p，S=Σp，r=p/S。不能假定 S 在实数上恰好为 1。连续动作概率为
q_i=1/16+(11/16)r_i。
对物理 occurrence 的 q 敏感度先通过共享 tensor 汇总为 canonical s。归一化的 Jacobian 为 DN(p)=(I−r1ᵀ)/S。

原代数参考采用 formal softmax 矩阵 Jp=diag(p)−ppᵀ。虽然保存词不必精确归一，
DN(p)Jp=diag(r)−rrᵀ
仍严格成立，因为 (I−r1ᵀ)p=0。新 reverse 采用对称中心化矩阵
J*=diag(p)−ppᵀ/S，
它同样满足 DN(p)J*=diag(r)−rrᵀ。因此，在本代码全部概率使用都经过 p/S 的条件下，两者给出相同的实数 composite q 导数。若未来新增直接依赖未归一 p 的目标，这项替换不能自动沿用；本次没有这种使用。

给 raw-p cotangent g，J*g 的第 i 个坐标可写成
Σ_{j≠i} (p_i p_j/S)(g_i−g_j)。
源码每个 canonical actor 只做十个 unordered pairs：把 pair term 加到 i、减到 j，再乘 policy pre-tanh 斜率
a_i=1.5(1−tanh(z_i)^2)。
z_i 是原保存 F32 preactivation，native 的 tanh 用独立 Torch F64 调用，reference 的 tanh 用原 math.tanh 调用。两者都只定义声明的连续 lift，不把 F32 tanh 的舍入值伪装成实数函数的精确值。

若直接用 q 敏感度和 logit 方向 h_i=a_i d_i，则同一导数等于
(11/16)Σ_{i<j} r_i r_j(s_i−s_j)(h_i−h_j)。
这解释为何在成对差后保留 F64 比两个大坐标先各自落 F32 再相减更合适。新 native 实现仍是完整 reverse：它不只求这一个 policy_b 对比方向，不调用 JVP helper，也不省略 linear 的 input、weight、bias adjoints。policy_b[0]−policy_b[1] 仍在最后从实际全参数 F64 VJP 中读取。

alias 语义不变。相同公开信息类使用同一个 canonical state 和 actor live tensor，所有 occurrence 的概率和 continuation 路径先由 autograd 累加，再进入唯一 policy reverse。重复的实际前向只用于原字审计，不能作为独立 actor 决策。全 cohort 的八个 root 不同、无跨 context child alias 的准入仍由完整原接收报告绑定。

## 5. 两个 mass 通道与费用

原 80 个 raw weights 同时包括 72 条 child-conditional mass 与 root STOP 加七组总 mass。固定公开 DAG 的 terminal/raw-weight adjoint 来自未改的 recursive core/bridge，完整两通道再回传共同参数。子组归一化和根 reach 的导数都保留，不能只传 terminal cotangent 或只传 root policy。

三目标仍为原 mean、alpha=1/4 且 F(u)=9u/8+u³/64 的 NDU、以及 resource=19/64−fee。net terminal 的 fee 只在原 Q32 锚中扣一次。未新增 running reward 或 learnable profile。每个 context 根值及其 cotangent 未先除八，本功能菜单无额外重复平均。当前功能通过也不表示可在未取得共同 θF 时开始真实公平训练三臂。

## 6. 数值保证的层级

本包不声称“提高精度必定通过”。F64 仍有舍入、有限求逆残差和库函数差异；是否满足原门必须以新唯一实际运行的完整记录为准。原先 13 项失败不因新结果变化而改判。

能证明的精确陈述是上述实数链式公式及参数/alias 映射。常用 γ_n 舍入分析只在其无溢出、相关 normal 运算等前提下适用；不能把一句“使用 F64”当成对全部网络的严格 forward/backward error certificate。本包的有限门是原数值功能比较，不是区间证明。native/reference 都发生溢出或 nonfinite 时直接拒绝；F32 导出溢出单列不可导出，不能偷偷当作零。

若只分析最终一次 F32 RNE 导出，对有限不溢出的两个 F64 梯度词，导出对比误差不超过两次独立舍入的绝对误差之和。normal 区间可用对应半 ulp，subnormal 可用 2^-150 的绝对半格；若还要约束相对真实导数的总误差，必须再加两个坐标在导出前的误差。原失败表没有这些旧坐标，不足以给出它们。新包保存本次五个 F64 词和本次导出词，能够在另定纯数据合同下精确量化本次最终导出损失；它不能逆推出旧13项的全部发生位置。

新 record 也保存每个实际到达的 canonical actor 输入 raw-p cotangent 与输出 pre-tanh cotangent，最多 8×6×16=768 条。没有遍历的支路不伪造记录。两类原生 policy 系数与 backward 诊断不进入独立 JVP 的输入，其输出也不反过来填充原生梯度。完整参数梯度只保留原有 block hashes/shape/有限性与检查投影，新增少量五词诊断不等于把全部 VJP 数组变成独立可重建的证明。

## 7. 完整功能门与字节门

原 48 quality VJP、24 objective VJP、16 channel VJP、8 alias VJP，加 24 actor-only VJP 全保留。独立一阶检查仍是原 48 JVP、3792 matvec、640 个 math.tanh。native 新增独立 640 个 F64 tanh scalar 系数计算；这是明确计费的新工作，不隐含于“无额外模型 forward”。16 图各 40，alias 的第九次 physical actor 调用复用经过原 preactivation/p 源词核对的 canonical 系数。

原 216 方向和 960 actor 坐标使用完全相同的 abs/rel 门；原 24 值比较、5056 点值关系、各 6,616,984 个 channel/alias 参数词检查不变。再把全部新16个实际 FORWARD.bin 逐件完整读取，和原 manifest 以及独立 binary reception 交叉绑定的 SHA/bytes 作无容差比较。该额外读取是 58,365,696 B 输出验证工作，并在 CPU/wall 预算内；最终 publication 仍另一次完整封存实际存在文件。

只有菜单完成、所有原数值门和所有前向容器身份通过、外部真实正常终态以及完整产物都成立，才能称新 F64 local-lift 功能通过。若数值比较或容器 SHA 不同，完整结果保留 exit1 mismatch；如果早期承诺、预算或异常阻断，保留实际前缀和原错误，不制造缺失测试。没有运行前填入“新13项已通过”。

## 8. 实现与依赖范围

新实现是 primal32_adjoint64.py 加 joint_ndu_bundle.py 的显式改造；独立 tangent 原文件不变，functional/runner 只适配新 precision/count/原字身份门。Python 3.12.3、Torch 2.14.1+cpu、既有 codec、core、bridge 和完整 train 数据与 checkpoint 继续按精确针准入。原文件、原失败、原 UNKNOWN 任务不动。本次不是旧作业重放：它有不同源码、不同导数实现、独立新 namespace 和明确新增诊断。

PyTorch 官方自定义 Function 文档规定 forward/backward 与 save_for_backward 的接口；本源码所有 custom backward 标 once_differentiable，不提供高阶导数：
- https://docs.pytorch.org/docs/stable/notes/extending.html
- https://docs.pytorch.org/docs/stable/generated/torch.autograd.function.FunctionCtx.save_for_backward.html
- https://docs.pytorch.org/docs/stable/notes/numerical_accuracy.html

这些官方页面用于一般 API/有限精度说明，stable 页面不被冒称为已安装 2.14.1 的逐字源码。实际版本、解释器、源文件和载体仍由具体 INPUT 的正常准入决定。

功能结果最多支持该固定 partial 点、固定公开图、声明的连续 lift 在这个有限检查菜单上的一致性。它不证明全参数每个 Jacobian 元素、任意未来分区、硬 codec/Q32/Hamilton/F32 可微、原96κ已全过、全局NDU训练完成、基础 encoder 被训练，或 Rust/MP1/HIA 已装载运行相同模型。
