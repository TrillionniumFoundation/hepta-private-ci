# 六组件诊断：从实际已保存证据定位下一项权重目标

本诊断只使用完成的 TRAIN、拟合、selection、TEST 原件及固定源码。没有新 DP、PMF、head forward、fit、抽样或 TEST。它区分可直接读到的电路、已证数值事实、质量结果与尚无证据的机制假说。原生运行时事务/回滚能力和 Laya 真实权重的其他研究应分别引用，不能由这个 E6 控制任务替代。

## 1. 先定位本轮真正执行的电路

[loader.py](candidate/loader.py) 固定要求 actor.family=renewal，n_grid=31，w1 为 48×85、w2 为 4×48。其基本路径是：

public43 + mass33 + forecast-bank9 → tanh48 → continuation3 / belief-logit1。

本轮 residual 的输入是 hidden48 + 常数 + exact fee 的 F64词 + remaining tick/6 + shift + scale，共 53 维；只有三个 continuation 残差行被编辑。head 重建与原 Actor 输出逐 word 一致，这验证了提取接口的功能身份，不证明它保留了最优决策所需全部信息。

Original public43 含 tick、budget、elapsed、charges、broken、pending 及 due 距离、最后观测符号/可靠度、价格、失败概率、六时段观测/时间配置、六个 drive 和 prior width。mass 经已固定 transition tables 更新，并在完成观测时按 emission law 做 Bayes 更新；bank 是三个 horizon、三个 threshold 的累积概率。原接口与全部依赖的 hashes 位于 ASSETS 和 SOURCE_MANIFEST。

## 2. 逐组件的证据边界

| 组件 | 本轮实际接口和可编辑性 | 已见证据 | 还不能判定的部分 |
|---|---|---|---|
| 状态表示 | 85→48 冻结表示；追加 fee/time/shift/scale 后给 3×53 线性 residual | TRAIN 60,984 fee 节点；原 Actor 与重建 230,540 head word 相同 | 未保存学生逐节点分数/occupancy；没有特征碰撞、margin 可表示性或 encoder 最优性证书 |
| First-Passage / Reset | renewal table 的 mass 传播固定；task 中 REPAIR 只恢复 broken sensor；current-at-due/pending 是明确状态机 | 结构图、fee DAG、deadline 与完整合法 mask 已执行和校验 | 没有单独编辑/复验 first-passage kernel；当前 renewal 分支没有执行 GRU reset gate。不能把 sensor repair 当作 learned reset 权重修复 |
| Call / Put 双通道 | 这里暴露的是 threshold probability bank 与 terminal ±d−shift、STOP0；不是完整实盘期权定价通道 | root 固定 terminal 与精确最佳立即 terminal 在 128/128 training root 相同；自由终端 teacher root gap 皆0 | 没有对实际 Hepta Neuron 全 Call/Put 张量/定价接口的独立质量资格；不由此推断所有双通道无缺陷 |
| Belief | 原 E6 使用 learned logit 的 sigmoid；非 E6 wrapper 的 terminal 使用 learned-law deadline posterior | 行动始终取 learned posterior，独立 law 只用于环境评价；zero159 与 E6 在 source 上就不同 | 没有把独立-law truth posterior提供给政策；没有 belief calibration 或两个 terminal decoder 差异的逐状态因果分解 |
| Continuation Q | WAIT/READ/REPAIR 三个 residual 行，正是本轮159坐标 | common-G 谱解已认证近最优；Adam 同坐标目标更高；两臂原端点保留 | compiled LS 最优不等于动作 margin 或策略 regret 最优；不是完整 readout 策略类质量的最优性证书 |
| NDU 价值控制 | teacher 优化 fixed-η hinge 标量；selection/test 要求 mean、risk、calls 三预算及 J | selection所有尺度拒绝；TEST经验结果出现 risk/J 与 mean/calls 的权衡；30联合门/6primary全未通过 | 未求三预算可行的全局最优教师；未证明别的 η、特征、半径或159策略不可能成功；logical calls 与真实 CPU成本是分开记账 |

本表的 Call/Put 与 First-Passage 结论是“此实验覆盖到哪里”，不是对六组件统称全部修复。

## 3. teacher、终端自由度与 continuation 机会的分解

令 V* 是同 learned-law、同 fee DAG、同 fixed terminal 的最优 teacher，Vfree 是允许全部 terminal 的 teacher。两者都含当前/未来 call，均省略相同 −η/4。

已有128world保存值严格给出 Vfree_root−V*_root=0。root 固定 terminal 同时恰是精确最佳立即 terminal，没有 root terminal 数值选择损失。相对于这个立即决策，restricted teacher 的 continuation option gain 在71个world为正，均值约0.1114202459，最大约0.4342179175。root选择为WAIT68、READ3、SUBMIT_0 31、SUBMIT_1 26。

因此，当前训练集上存在已保存的 continuation 价值信号，而自由终端许可并未增加该 teacher 的 root 值。这支持把下一次有界检查集中到 continuation 分数与价值目标的对应上。它没有证明同一159线性残差能实现整套 teacher，也没有证明该 teacher 同时满足 E6 的三预算。

root的 REPAIR 不出现由初始 broken=false 和合法 mask 决定，不能解读成 REPAIR 权重无用。本诊断固定使用全部128个原world，没有另选示例。只读分解的原 RESULT 私有 SHA 为 5bd8bcf091b1d7b3463d6018b2f5b3503e13271cbb8c13f3ac246f6be50a4a11，公开汇总见 [SAVED_ROOT_PUBLIC_FACTS.json](diagnostics/SAVED_ROOT_PUBLIC_FACTS.json)。

## 4. 能证明的 regret 关系与缺失的数值项

在同一 law、同一 DAG、同一固定 terminal 动作类内，令学生实际行动为 π_i、其访问概率为 μ_i。保存 teacher 定义给

\[
V^*_{\rm root}-V^\pi_{\rm root}
=\sum_i\mu_i\bigl(V_i^*-Q_i^*(\pi_i)\bigr).
\]

理想 continuation 分数 q* 与 Bellman Q* 在节点上是正比例 A_i 的仿射关系。若实际 decoder 分数误差 ε_i 覆盖所有合法 continuation，原最低索引 argmax 满足

\[
0\le V^*_{\rm root}-V^\pi_{\rm root}
\le \sum_i2\mu_iA_i\epsilon_i
\le72\max_i\epsilon_i,
\]

最后一步使用最多六个可继续节点和 A≤6。无 continuation 的 terminal 层无需该误差项。自由终端 teacher 的差再加已保存的 terminal freedom gap。

但当前记录没有学生逐节点实际分数或学生 occupancy。因此不能把 ε_i 或右式数值凭空填入；也不能用 teacher occupancy 替代 μ_i。训练MSE对测试world没有自动覆盖保证。

设 bar_y=RN64(q*−p)，实际分数 s，实数解释的参数点积 θᵀφ，则

\[
s-q^*=(\theta^\top\phi-\bar y)+(\bar y-(q^*-p))+
(s-(p+\theta^\top\phi)).
\]

三个项依次是拟合误差、目标写入舍入、实际 matvec/parent加法舍入。原最大目标写入误差约5.55×10⁻¹⁷只覆盖中项；51个受限标签改变还包含 parent 加法和 tie 效应。没有完整算术界，不能把该小数字单独乘72冒充策略 regret 证书。

Gram 采用 F64 权重/BLAS归约/对称化/ridge相加。exact LDL 证书对保存 G/b/c 有效；从它到真实逐行 MSE仍需编译误差外包 κ_R。若有 |fhat−frow|≤κ_R，则 row-objective 次优差上界才可加2κ_R。当前 κ_R 未被计算。完整证明与条件见 [REGRET_PROOF.zh.md](proof/REGRET_PROOF.zh.md)，由独立方法论审查提供，原证明 SHA fa6aecc00a1653e51027c48bd5f7da28d360a5778469991cde106386bfe7f53a。

## 5. 为什么继续增加同目标训练步数不是当前已证路径

直接端点距这个声明二次型的全球最优值至多约1.899×10⁻¹⁵；同目标的进一步优化空间已有证书约束。Adam仍可降低其自身约0.00065244的编译目标差，但本轮更低目标的direct端点及其预定尺度也未获selection资格。当前证据不支持把“再多跑同目标优化”当成已解决 NDU 质量问题的方法。

这里有三个明确而不同的目标层：

1. 共同 compiled quadratic 的最优性；
2. 固定特征/球/terminal 类中实际动作的 margin 与受限 surrogate regret；
3. 原完整 PMF 上的 mean、CVaR、calls、J 及总体置信门。

本轮关闭了第1层的数值求解问题，并实测第3层未通过；第2层缺少学生分数与occupancy的绑定诊断。不能把这段缺失用“encoder坏了”或“terminal坏了”填上。

## 6. 下一项有证据的可编辑目标

首要对象是**相对于固定 terminal 的 continuation decision margin 及其 NDU 预算代价**，而非盲目放大所有 residual：

- 先在已经曝光的保存训练支持上，单独冻结只读/有界 margin 诊断。使用原phi、parent、teacher target和实际学生分数字节，区分标签舍入、参数族逼近、推理算术及访问加权误差。若需要新增head或occupancy调用，必须独立计数和授权，不能并入本轮“0新增”诊断。
- 以相同训练包向两臂开放相同信息，明确是否将 teacher 改为三预算可行的目标、是否改变节点权重。候选依赖的额外oracle/occupancy只向一个臂开放会破坏匹配对照。
- 查清 zero-wrapper 的 terminal/belief 变化与原 E6 的关系，保留真正 E6安全回退与本轮zero回退的区别。新的回退规则需要新协议，不能倒改当前已报告的结果。
- 新目标、menu、阈值和停止规则在新的选择/测试数据之前冻结。当前128+64+2048条抽样记录已曝光；任何后续验证不得继续称它们为未访问holdout。

若这些检查找出具体决策冲突，才有依据选择某行权重、扩充状态特征或改 terminal/control接口。本轮支持的是这样的具体诊断入口，尚未给出可在实盘采用的六模块联合修复。
