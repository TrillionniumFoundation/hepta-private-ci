# root_moment_eta5 训练源码独立静审

## 结论与范围

限定本次两份生产修改、8 项测试及来源接线，未发现确定的数学或执行阻断。此为源码审阅，测试与真实训练尚未由本审阅者运行；不将新 surrogate、普通 Torch 数值或两行 fixture 等同于物理 q+、外向区间或总体误差证书。

完整读取并首末核同 12 件、106,233 B：交付索引、8 候选文件、原 common.py、原 model.py（parent_model.py 别名）、原 train.py。固定父 ref 为 e0d4ad9ec4526b10e952214d3b83b73d9b6688a5。
交付索引 291e79dcc2475fab17c18a216e82d9843c92a8a4，4,861 B / a40d08c8590aaef5dba27b3037d64675fbb6aefcccb4031faac9ebbcc3945498。
本文行号均指交付中的完整源，不指宿主已装配文件。

## 1. 概率和奖励两条梯度均保留

model.py:38–40 实际计算
    M_x = Σ_l p_xl exp(−5(g_xl − FEE c_l))。
model.py:175–184 在同一次 tree、terminal_mass、flat_rewards 上取得 p/g/c；新增字段没有 detach、NumPy 转换或重新生成树。
train.py:59–67 直接对非空、同形、一维、有限且严格正的逐输入 M_x 取均值；136–140 将它直接交 loss.backward()。

固定输入权重 μ 和固定叶成本 c 时，r=g−FEE c，
    ∇M = Σ_xl μ_x exp(−5r_xl)(∇p_xl − 5p_xl∇g_xl)，
    ∇J = −∇M/(5M)，J=−log(M)/5。
因此概率项与奖励项都进入训练图。c 不需 requires_grad，但 E[c] 的导数仍为 Σ μ c ∇p，不能删掉其分布依赖。
model.py:12 的 FEE=5e−6 和原 costs 构造逐字未变；代码在每叶指数内扣成本，而非把平均成本或平均 utility 先放进指数。
日志 detach 发生在 backward 后（train.py:153–159），没有反向影响实际 loss。

## 2. 默认 mean_utility 的兼容性

已机械正反重构整个 ROOT_MOMENT_ETA5.patch：model 三 hunk +18/−4，train 六 hunk +37/−7，共九 hunk +55/−11，无 fuzz。
模型 objective 前的整个原 class、static 分支、exported、训练原校验前缀与完整 main 均逐字相同；FEE 常量逐字相同。
动态默认分支仅将原 flat_rewards 的返回值命名为 rewards，再使用相同乘法/求和和原字段；root exp 分支不会进入。
默认 loss 仍是原表达式 −outcome["utility"].mean()。默认日志不增加 root 字段；原 CLI/main 没有改成新目标。

这支持相同输入、参数和执行语义下原张量计算保持；实际位级相同仍由待运行的 torch.equal 回归核验，不在静审中预填。
test_default_model_values_and_gradients_match_parent 使用完整原模型别名，覆盖四个 arm 和 joint greedy；逐字段、全部参数、已有梯度及 None 梯度检查恰当。
新模式对 static/greedy 及未知模式提前拒绝；fit 的不合法模式在 output/model/data 访问前拒绝。

## 3. 分批均值与根目标语义

train.py:71–91 将逐输入值按原顺序连接后取均值，最后不足 64 行的批次没有被等权当成完整批次。
固定同一参数点，对任意划分，M_all = Σ_b (n_b/N) M_b；可微处其导数同样成立。不同大小的两个 batch 直接等权平均则一般错误。
测试的 1+3 分割和显式 moments=[1,4] 共同区分样本加权均值、log(mean) 与 mean(log)。
代码没有平均 conditional CE，也没有 exp(mean utility)。
每个 batch 已更新参数后不能再使用上述固定参数恒等式；协议已明确。固定全数据 M 与 −log(M)/5 的最优点关系不意味着 Adam 轨迹或随机 batch 梯度相同。

## 4. 八项预期与 oracle 的独立程度

| 测试范围 | 独立来源及实际检查边界 |
|---|---|
| 两叶均值增、根 CE 降 | 手算 U′=1/4，J′=1/4−tanh(5θ)，θ=1/4；另有 M 的标量解析导数与中心差分。符号正确。 |
| 概率参数 | p=σ(θ)，导数 p(1−p)(e^-1−e^-4)；非零要求能抓到概率路径 detach。 |
| 奖励参数 | 导数 −5(1/4)e^(−5θ)；负号、系数与固定概率一致。 |
| 固定 FEE 成本 | 6080/14496 为原真实叶成本；检查期望成本和净回报 moment 经概率产生导数。FEE 本身另由源码固定为原字面值。 |
| 分批 | 固定参数 1+3 加权值/导数，以及 [1,4] 的算术均值 2.5、梯度各 0.5。 |
| 默认回归 | 完整父类，五种配置，原字段及梯度精确比较；不是手写父模型替身。 |
| 真实 320 叶 | CountedModel 仅计数并 super() 委派真实 tree/reward；检查 (2,320)、单次调用、完整逐叶标量 exp/fsum、原字段、score_training 与有限梯度。 |
| 拒绝边界 | 未知模式、static/greedy 新模式、空/非正/非有限/错误 rank moment；指定异常位置有实际断言。 |

320 叶 oracle 的独立性应精确表述：test_root_mode_one_tree_and_independent_leaf_oracle:214–220 使用模型返回的 p、g、cost，独立以 Python math.exp/math.fsum 核聚合；它不是另一套独立重建的概率树、奖励函数或物理成本计数器。
该测试对 actor/generator 梯度检查存在且有限，不检查所有参数梯度与独立解析式逐项相等，也未要求这些特定真实模型梯度均非零。
非零概率/奖励导数的独立 oracle 来自前面的标量案例。当前计划没有把这些有限检查宣称为全图 AD、全参数域或物理费用证明，故上述是范围界限，不是已发现的 blocker。

fixture 中原始 F64 输入/目标均为可精确表示的 dyadic 值，转 F32 再由原 tensor_data 转回 F64 不改变这些值；score_training 的数组逐字比较有相同输入依据。
8 个实际 unittest 方法名与 SEMANTIC_TEST_PLAN 完全相等；我未运行任何方法或其 finite difference。

## 5. 接入与费用界限

原 common.initial 在调用时导入同目录 candidate model，fit 的三种动态 arm 可取得新增模式；旧 main 仍默认 mean_utility。Root/repository 正在另做 matched 训练入口，本报告不替代该入口的来源、runtime、资格和资源门。
新 loss 的正 moment 检查没有扩大原质量/概率/成本门。完整 320 叶模型与训练数据范围的原先假设仍须由实际入口保持。
若计划是 600×64 更新加两次 1078 行评分，显式前向 exp 元素数 320(600×64+2×1078)=12,977,920，协议算式正确；它不含完整模型、AD、IO 和墙钟费用。
测试无训练数据/checkpoint/RNG读取或优化器更新，但真正运行时包含 Torch 前向/反向，不能称零模型数值资格。
本审不新增测试门、不修改原候选；实际 8 项结果、matched 600 步结果和新预算均保持未运行/待 Root 核收。

## 行为与可复核记录

只进行完整不可变 Git 读取、确定性 JS 文本/差分/SHA 核验和报告 blobs 全文回读；0 候选 import、AST、Torch/NumPy 数值、模型、AD、H、宿主写或 ref 更新。
READ_IDENTITIES.json 保存所有 12 原件 pin、正反差分与不变区域检查。数学结论直接对应本固定来源，不扩为一般 NDU 或新训练获益。
