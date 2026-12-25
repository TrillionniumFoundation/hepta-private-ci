# root_moment_eta5：原联合树的最小训练接线（源码候选）

## 1. 交付边界

本包只修改原 model.py 和 train.py；固定父版本、逐文件 SHA、完整替换源与零 fuzz 补丁列在 SOURCE_BINDINGS.json。两文件共 9 个 hunk，增加 55 行、删除 11 行。原 common.py、训练 CLI/main、原 checkpoint 格式、优化器与学习率均不修改。测试独立导入完整原 model.py 的字节别名 parent_model.py，不使用替身模型。

本次只创建不可变 Git blobs 并全文读回。候选没有 import、AST/编译、模型计算、数值测试、训练、H 或 ref 更新。八项测试均是待 Root 运行的源码，没有实际通过结论。

## 2. 目标与两处代码落点

原动态树共有 320 叶，顺序和各路宽度保持 STOP/T/TI/I/IT = 10/100/100/10/100。对输入 x，原同一次 tree 产生概率 p_xl、原质量回报 g_xl 与固定路成本 c_l。FEE 保持 5e-6，eta 固定为 5。新模式计算：

    r_xl = g_xl − FEE*c_l
    M_x = sum_l p_xl * exp(−5*r_xl)
    loss = mean_x M_x

model.JointLowCost.objective(..., objective_mode="root_moment_eta5") 在同一份 mass/rewards 上增加逐输入 root_moment_eta5 字段；不会再次生成树，也不重新采样叶。旧 quality、macs、utility、mass、route_mass 运算不变。没有对概率或奖励路径 detach。

train.fit(..., objective_mode="root_moment_eta5") 将该字段直接传给 _training_loss，取一维非空、有限且严格正 moment 的样本均值，然后沿原 loss.backward()/Adam 路径执行。score_training 另存逐输入 moment 和其均值；更新日志只在 backward 之后取 detached 标量供记录。日志值不反馈进 loss。

两函数默认 objective_mode="mean_utility"。默认 loss 仍严格是 -outcome["utility"].mean()，无新增 exp。原 main() 全文字节不变，仍调用默认模式；这里没有偷偷改变原十二 fit 的 CLI 计划。

新模式限定原随机 320 叶动态树，适用于 actor_only/generator_only/joint 的已有训练开关。static_T 是原 100 叶静态实验，greedy 是另一个离散控制图；两者若显式选择新模式均提前拒绝，不能被误记为该 320 叶训练合同。它们的旧默认行为保留。

## 3. 梯度关系与保证范围

固定输入权重 μ 时，M = sum_x μ_x M_x，J = −log(M)/5。完整 M>0 上，最小化 M、最小化 log(M) 与最大化 J 的全局最优点相同。其梯度满足：

    grad M = sum_x,l μ_x exp(−5*r_xl)
             * (grad p_xl − 5*p_xl*grad r_xl)
    grad J = −grad M / (5*M)

因此新实现同时保留概率和回报两条导数通路。c_l 不随参数变化，只表示 grad r 没有 grad c 项；期望成本仍有 sum μ_x*c_l*grad p_xl，不能把固定成本误当成期望成本的零梯度。

本 loss 没有 exp(已经平均的 utility)，没有平均 conditional CE，也没有对随机 batch 的 moment 取 log。相同参数点处，将同一数据集合分成多个 batch，按各自样本数加权其 mean(M_x)，可精确恢复全数据 mean(M_x) 的代数式，导数也相同。若每个 batch 之间已更新参数，则不适用这个相同参数点等式。

独立均匀抽样下 batch mean moment 及其可交换导数可无偏估计固定数据均值；本包不把任何既有固定 batch 表称为实际无偏性实证。随机 log(batch moment) 及其比值梯度一般不具备该无偏性，其期望的极小点也不自动等于完整 log M 的极小点。Adam 状态、缩放与随机批次会使两种训练轨迹不同；本包没有承诺训练性能提高。

## 4. 必要语义回归

test_root_moment_eta5.py 提供八个 unittest 方法，精确名字、解析 oracle 与容差见 SEMANTIC_TEST_PLAN.json。

- 两叶同权例 r± = 1/2 + θ/4 ± θ，在 θ=1/4 有 U'=1/4>0，而 J'=1/4−tanh(5θ)<0；同时检查 moment 的自动微分与中心差分。
- 分别改变概率 logit 与奖励参数，自动微分和独立标量解析式/中心差分比较。
- 叶成本固定时，核对成本仍通过概率导数贡献，且净回报 moment 真正包含原 FEE。
- 四输入按 1+3 分批，样本数加权后的 loss 和梯度恢复同一参数点完整 M；等权平均两个不同大小 batch 特意不相等。
- 使用真实完整父模型，覆盖四个原训练臂及 joint greedy 默认路径，逐字段和逐参数梯度 torch.equal。
- 使用真实新模型的计数子类，super() 委派保留实际张量计算，核单次 tree/rewards、完整 320 叶独立 math.fsum/exp oracle、控制器/生成器梯度及 score_training 输出。
- 验证未知模式、static/greedy 新模式及空、非正、非有限、错误 rank 的 moment 拒绝；fit 模式拒绝发生在 output/model/data 访问之前。

这些 fixture 只使用显式确定性数组，无随机数、checkpoint、训练数据读取或优化器更新。它们运行时仍会调用真实 Torch 模型及反向传播，不能称为纯 stdlib 或零模型资格。测试中的 log 仅属于两叶解析反例，不进入训练目标。

## 5. 资源与后继实际计划

原输入数据、600 步、batch_size=64 和学习率没有在本包中重新授权。Root 后续须固定新 profile 的源、实际训练数据、解释器/NumPy/Torch epoch、有限运行预算及收尾入口；原 SOURCE_FREEZE/qualification 不会自动准入修改后的源码。

新模式每次 objective 显式增加 N*320 个前向 exp 元素及相关乘法/求和、保存的反向图与 AD 工作。若未来仍采用每 fit 600×64 更新和两次 1078 行全训练评分，仅该显式前向 exp 计数公式是 320*(600*64+2*1078)=12,977,920；这是条件性计划量，不是已经执行的费用，也不包括全部 tensor/AD/IO 成本。原模式没有这些新增 exp。新模式的记录另加 moment 数组/字段，后继应登记输出费用。

最小测试装配是候选 model.py/train.py/test_root_moment_eta5.py 加两份已固定原件：common.py 和从原 model.py 全字节物化的 parent_model.py。Root 固定运行库后可用同目录 python -B test_root_moment_eta5.py；本包不提供假填 executable、H、资格结果或已执行预算。

## 6. 与实际科学结论的分离

这是连续概率、普通 F64 Torch 的训练 surrogate。原 softmax/320 叶概率图的可微性不等于物理整数 q+ 律可微；新 loss 也不是 160-bit 外向区间证书。原目标域权重、当前外部域、物理路径 MAC、完成预算及原五门/九门均不由此替换。

本包不改变任何旧 checkpoint、旧结果或外部已曝光数据的身份。旧平均效用训练目标与根 eta=5 CE 目标的差距是可定位的目标差异；不能据此认定它是此前三个外部负结果的已证唯一原因，也不能推断新训练或新约束 profile 会放行这些点。
