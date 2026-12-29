# 全885坐标、固定基线和独立外部风险门

## 1. 对象与已有结果

参数 θ 按 fg_parameters.SHAPES 的固定顺序有九块、885 个 F64 标量。它不是 Optional 图的847字派生 anchor，也不是旧78坐标的另一别名。原weighted-root已经实现并执行过完整九块NDU反向和一次三提案；v2建立独立的最多16轮科学入口、绝对基线门与同源成功资格准入。原v1及原件不覆盖。

输入 x 是可见 masked64。固定目标映射产生供离线打分的条件联合 law；它不是送给 forward 的 realized target。冻结可见核 K 仍依赖当前公开状态，其 dK/dstate 不为零。拟合固定核参数和学习目标映射不在本合同。

## 2. 两个不同的目标

令 CE_eta(p,z)=-(log sum_j p_j exp(-eta z_j))/eta，eta=4。原每节点 Emit 值为该节点完整 target/token 条件终端 CE 减去3单位费。每个 Continue 用原 weighted implicit H(state,children,p_plus) 减去18单位费；在节点按原三动作概率作CE。最后跨context作CE并扣一次根初始化1单位费。此量记 J(θ)。H的系数、有限128步实现、导数和准入范围全部继承原字；本片没有重新定义H。

物理外部风险 C(θ) 是实际21条终端路径的完整概率积分：
- 路径概率来自 actor 与可见核的乘积；
- 深度 d 的实际部署工作为 4+18d，d=0,1,2；
- 先在每叶积分完整 target/token 的终端指数矩，再跨真实路径和context积分净费用。

C不是将平均费用从J或CE外扣，也不是NDU的训练credit。原external_adjoint返回负C的全九块VJP；原weighted_control_adjoint返回负J的全九块VJP。二者共享一个已返回、已保存的真实400-state forward及其terminal对象，反向没有混用两种credit。

## 3. 固定锚不能跟着被优化模型漂移

单独保存 θ_B 的全部九块原字，实际执行无actor、无kernel、无QVI tick的静态Emit3，得到 B=C_static(θ_B)。所有试探中的encoder、initial adapter、body、driver、actor和head都允许变化；θ_B从不变化。

旧Frozen Emit要求当前root state/head与旧锚一致，因而有78坐标限制。这里不能保留那个断言再自称全885可训练。新接口仅要求独立基线身份不变，并以实际C(θ)>=B作为绝对门。候选0始终是独立静态基线；若动态候选无可行改进，部署可以仍选基线。

## 4. 有限两阶段规则

每次机会先付费评估当前(θ,J,C)，然后再付费评估当前梯度：
- C<B：采用 loss=-C 的完整VJP，称可行性恢复阶段。
- C>=B：采用 loss=-J 的完整VJP，称NDU改善阶段。

方向除以 max(1,全885梯度L2范数)。三个固定候选分别为 clip(θ-α g/scale,-16,16)，α=1/2,1/4,1/8。本v2科学stage的三个投影候选全部实际执行，包括字节相同的零步；物理拒绝、已付失败和正常返回逐项记录。v1 callable API的零步跳过仅保留为默认兼容行为，stage显式关闭跳过。

恢复阶段只接受 C_trial>C_current+1e-10；改善阶段只接受 C_trial>=B 且 J_trial>J_current+1e-10。按当前阶段目标最大值、再按原候选index选取。若没有合格改善即终止；最多16次机会，不调步长、不延长、不换数据。恢复阶段改善不等于已满足原约束；只有实际跨过B才进入第二阶段。

这是固定有限搜索与浮点门。它不保证可行域非空、收敛到KKT点、全局最优、实数下严格风险保证或总体优势。标准库CE与原外部CE对照的3e-13容差只检查实现一致性；硬门本身没有把该容差加在B上放宽准入。

## 5. 完整梯度与费用

反向保留head直接项、actor score及输入、可见核概率状态项、implicit NDU偏好状态项、所有child carry的四数组、held drive、唯一initial deposition、adapter、encoder与目标law输入项。九块结果不经过旧 restricted_gradient。

每个完整反事实树实际算21个状态/head节点和20条16-tick边，即每context320 ticks。一次进入的训练机会固定有当前metric、当前gradient及三个trial共5个完整树尝试；三次trial失败也不退款。训练树的计算不能按一条4/22/40部署路径标价。原counting仅观察已列的Python算子边界，不计成逐机器指令或硬件时间证明；本片另存总wall/bytes。

## 6. 首次桥资格的预先固定范围

仅用已有公开合成fixture检查新API，不读取历史数组或新数据：
- 两种完整梯度各1图；
- 九块各一个固定方向、两个步长、正负各1图，共36图，同时得到36个双目标FD比较；
- 一次完整合成step最多且验收要求5图；
- 合计43图、3次完整反向，6个参数准入拒绝。
四个删块反例只与已保存的同方向FD比较，不为负对照另算forward。实际计数还须匹配44个prepare/initial、13760个q.step、60个q.pullback、3个initial_pullback及903个actor调用。失败只保留原前缀，不能改fixture或阈值补跑。

这不是旧128-forward资格的重复，也不是科学训练或held-out实验。另加3个纯控制夹具，共90次mock assessment，0真实图/反向；检查首次无接受即停、Phase I→II和CE拒绝。真实43/36/3矩阵不变。原件规模和科学耗时未测得；正常环境/资源准入仍是执行前门。

## 7. 完整开发阶段与仍缺失的自然闭环

run_bridge_stage.py 与 execution/execute_stage.py 明确区分 qualify/train。资格导出的17数组包括全部885原始参数、观测、mean、固定可见kernel和离线目标映射。train从同版本成功资格快照恢复；不再次调用fixture或使用资格step的赢家作为新初始化。新训练实际重算Emit3并要求其CE字与资格值一致，随后最多16轮/48提案/80图/16反向。首次无合格提案即止，所有早停和拒绝成本照实报告。

最终固定菜单为静态基线、初始动态、最终动态，使用同一次开发运行已经保存的完整值，不追加forward。不声称这两个已暴露context是selection独立样本；没有evaluation重选择或新泛化结论。整个原资格目录及source/env/PROCESS/RESULT/manifest都在外层完整核验和复制，内层复验，再准入数组。实际h外层终态仍由root独立观察，文件本身不是外部进程真实性证明。

fg_cohorts仍只读取固定role自己的NPY与声明来源metadata，未在本科学stage使用；其独立来源真实性须外部证据。自然4×768→5、400→16、47808维codec终端、未来独立新来源组以及端到端自然训练/评价runner没有被此合成阶段替代。
