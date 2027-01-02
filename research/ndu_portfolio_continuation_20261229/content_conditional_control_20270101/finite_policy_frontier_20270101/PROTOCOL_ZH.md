# 有限信息树完整策略集合：预运行协议与证明

## 1. 本次新增范围与固定依赖

本候选复用 c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831 的三个 v2 数值模块，以及 62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50 的 interval_law.py、interval_node.py。五件基础源共 33,607 字节，逐件身份在 BASIS_PINS.json，原字节不得改动。本实验不读取或重跑此前 180 根、15 根或 8 个 enclosure 的结果文件。

新增内容是有限信息图上的完整相容策略类枚举、逐类完整区间传播、根节点比较和方向导数资格。本协议只适用于声明的有限图、条件律与共享决策约束；它没有提供经验条件律的校准、真实内容模型质量或连续无限策略空间的最优性证明。

叶值采用**精确有理数**：每个叶为共同右向参数上的仿射函数 \(u_\ell(\theta)=a_\ell+\theta z_\ell\)，其中 \(a_\ell,z_\ell\) 是 Fraction 原数。它们不是把 Python 的 -0.2 当成精确 -1/5。Profile、Direction、rate、fee 的语义仍是原冻结后端准入的 binary64 word 所对应的精确实数；整数参数也先转为有限 binary64 word。只有点值提议调用会把完整 child 区间的中点转成 binary64。父节点的矩、JVP、残差和误差门始终使用完整 child 区间。

## 2. 图、观察和全策略覆盖

图节点是 Leaf 或 Choice。每个 Choice 有一个 decision_key 及有序动作集合；具有相同 decision_key 的节点必须有相同动作标识集合。每个动作给出 source_child 和逐条 mark 的 child、rate、rate_jvp、fee、fee_jvp。child 节点 ID 在本合同中就是后继观察身份。不同 marks 指向同一个 child 时，必须共同使用同一个 child 策略候选，不能为每条 mark 单独选策略。费用仍逐条保留。

令 \(\Gamma\) 为所有 decision_key 到合法 action_id 的完整绑定。编译器按拓扑顺序处理节点，对每个动作，先取**不同 child ID** 的候选集合之积，再合并它们的 witness 和当前动作绑定。相同 key 出现不同 action_id 时，该组合没有全策略扩展，故在任何数值求解前拒绝。零概率 marks 也保留：其概率方向可能非零，且共享决策约束不能依据当下零质量被删除。

覆盖证明用拓扑归纳。任一完整策略在当前节点规定唯一动作，其每个不同 child 的限制由下层候选覆盖；这些限制来自同一完整策略，所以 witness 相容。反之，任一被保留的 witness 因所有同 key 节点动作集合一致，可在未绑定 key 上任意扩展成完整策略。该策略在本候选所遍历的子图上给出相同值和导数。候选因此是完整策略的等值类，而不是把未到达节点任意补默认动作后声称唯一策略。

枚举过程中不按 child 值大小剪枝。风险惩罚可使父值对某个 child 非单调，局部较小值仍可能产生较大根值。同一观察的多条 mark 共用 child 候选，也不允许将不同费用的 marks 合并为平均费用。

## 3. 每个策略类的值、JVP 和完整区间

对每条已固定策略，Euler 概率按原后端精确计算：
\[
p_0=1-h\sum_rq_r,\qquad p_r=hq_r,\qquad
dp_r=dh\,q_r+h\,dq_r,\quad dp_0=-\sum_rdp_r.
\]
对逐 mark 的净后继 \(Y_r=U_{\mathrm{child}(r)}-fee_r\) 及 \(DY_r=Z_{\mathrm{child}(r)}-dfee_r\)，完整区间矩为
\[
\mu=\sum_i p_iY_i,\quad d\mu=\sum_i(dp_iY_i+p_iDY_i),
\]
\[
v=\sum_{i<j}p_ip_j(Y_i-Y_j)^2,\quad
dv=\sum_{i<j}\left[(dp_ip_j+p_idp_j)(Y_i-Y_j)^2+
2p_ip_j(Y_i-Y_j)(DY_i-DY_j)\right].
\]
跨零平方使用下界零；零概率项的非零概率方向仍保留；同 child 的共享值和共享切向可符号抵消，但不同 fee/dfee 不抵消。实现直接复用冻结 interval_law.py。

每个相容候选首先调用冻结 euler_mark_jvp，输入是 child 中点 F64，仅取得提议及完整工作账。随后调用冻结 euler_interval_node，把原完整 child U/Z、原动作参数和提议一起传入。该调用以完整 RHS 区间计算 H 残差除以 \(m=1+h(\rho-\lambda)>0\) 的根包围，与全局根界相交，再包围 N/D。逐层归纳得到该完整策略类的真实根值和切向包含。

本实例中准入另外验证共同右邻域 \([0,1/16]\)：叶值保持非正，\(h>0,\rho\ge\lambda\ge0,\beta,c,q,fee\ge0\)，并以有理上界验证 \(h\sum q\le1\)。动作、拓扑和共享 key 在该邻域内固定；叶、profile、rate、fee 以声明方向仿射变化。此邻域门可以保守拒绝某些实际可行路径，不承诺准入所有可行参数路径。

价值和切向误差门原样沿用冻结 chain：分别为 \(2^{-45}(1+|\hat u|)\) 和 \(2^{-42}(1+|\hat z|)\)，按向下容差比较。原后端精度固定为 Decimal 96；极端参数、提议不可表示、区间过宽或任何预算失败都保留失败信息，不能放松门。

## 4. 根节点唯一性、精确 ties 和未分离

完整候选集记为 C，候选根区间为 \([l_c,u_c]\)。只有存在 \(l_c>\max_{d\ne c}u_d\) 时，才报告 UNIQUE_GLOBAL_BRANCH，并返回该策略类的 JVP 区间。还会报告未绑定 key 和扩展数；只有扩展数为 1 才声称完整全局策略唯一。

可能 active 集合为 \(P=\{c:u_c\ge\max_dl_d\}\)。所有真实最大值策略均在 P 中。对 P 之外的候选，严格上界已经低于某一可靠下界。

精确 tie 证据只能由内部有理 shadow 递推获得。首版限定 \(\lambda=\beta=0\)，且所有 child 有精确有理值：
\[
Q=\frac{\mu-hc}{1+h\rho}.
\]
它从原叶值、原概率/费用/profile 和当前完整 witness 递推，不使用返回 F64 point。shadow 结果必须落在完整区间证书内。若 additionally \(d\lambda=d\beta=0\) 且 child 切向也有有理证明，可同样精确计算该线性 H 分支的切向。其他情形明确返回 shadow unknown，而不是将区间相交、残差零或相同 F64 当成 tie。

仅当所有 P 成员具有相同精确有理 Q，且每个组外候选上界都**严格**小于 Q，才报告 EXACT_POINT_TIE_DIRECTIONAL_MAX。有限光滑分支最大值的右方向导数等于真正 active 分支导数的最大值；因此返回 \([\max_c Z_c^{lo},\max_c Z_c^{hi}]\)。这不等于值最优策略唯一。方向分支也只有严格切向区间分离时才标唯一。

其余情况报告 UNSEPARATED_ACTIVE_HULL，返回 P 的导数 hull \([\min_c Z_c^{lo},\max_c Z_c^{hi}]\)，不强行 tie-break。不完整 frontier 则不调用根比较器。任何合法候选因数值拒绝、预算或中断而缺少证书，均使整个实例保持 incomplete；本版没有用额外全策略上界剪除失败候选的通道。

## 5. 五个预定夹具

| 夹具 | 原始组合 | 冲突 | 新点提议根／enclosure | 预期 |
|---|---:|---:|---:|---|
| 非单调 child | 4 | 0 | 4／4 | 选择 child 值较低的策略 |
| 精确 point tie | 2 | 0 | 2／2 | 两条值分支精确 tie，右方向取 max |
| F64 同点的真 gap | 2 | 0 | 2／2 | 严格选择 A，不能按先枚举的 B 打破 tie |
| 重复 marks 同 child、不同 fee | 4 | 0 | 4／4 | 只枚举两种共同 child 策略 |
| 两个 child 共享 decision_key | 8 | 2 | 6／6 | 仅 AA、BB；AB、BA 在数值前拒绝 |
| 合计 | 20 | 2 | 18／18 | 固定计数，不在结果后修订 |

非单调例：child 的两个精确终端为 0 和 -1/5，后者方向为 1；child 的 H 是 2u，故其值分别为 0、-1/10，后者 JVP 为 1/2。根仍为 H=2u，\(\beta=3\)，等概率后继为 \((-1,child)\)。低 child 的根值为 \((49-3\sqrt{481})/40\)，高 child 为 \((5-3\sqrt5)/4\)，前者严格较大；选中分支 JVP 为
\[
(1-27/\sqrt{481})/8.
\]
对 \(\sqrt{481}\) 和 \(\sqrt5\) 分别用 512 位分母的有理上下界，独立检查整数平方不等式，再检查闭式值/JVP 界被后端区间包含。这两个整数平方证据单独计账，不是新参考 NDU 逆根。

精确 tie 例：两个叶为 \(-1-\theta\) 与 \(-1+\theta\)，H=2u，故根值同为 -1/2，方向为 -1/2 与 1/2。必须绑定原策略有理 shadow 后才取右方向 1/2。

微小 gap 例：H=2u，\(\beta=0\)，后继 \((-1,0)\)。先枚举 B（q=0），再枚举 A（q=\(2^{-55}\)）。A 的真值是 \(-1/2+2^{-56}\)，B 是 -1/2；两个提议 F64 均为 -0.5，但完整向外区间应严格分离，选 A。

重复 mark 例：三个 atoms 共享同一个 child。概率是 \((5/8,1/4,1/8)\)，费用 \((0,1/4,1/2)\)，费用方向 \((0,1/8,-1/16)\)。净 atoms 的随机费用方差精确为 1/32，方差方向为 1/512。child 有两种策略，根只形成两个共同选择，不形成八种独立 mark 选择。

共享 key 例：left 和 right 的 A/B 动作标签绑定同一个 key。两者的 A/B 值分别是 \((0,-1)\)、\((-1,0)\)；等概率根再经 H=2u。AA、BB 均为 -1/4；非法的 AB 会虚增为 0，所以必须在求解前拒绝 AB、BA，而非事后删除其较好结果。

另在非单调例已有结果上，把两个根值证书保守放宽为 [-1,0]，检查根比较返回 active hull。此处明确标为 comparison view，不重算提议或 enclosure，不构成第六次科学夹具。共六次根比较调用。

## 6. 有限硬界与工作账

通用单实例准入：最多 16 个节点，每节点最多 4 个动作，每动作 1–4 个 marks，单节点候选上界 64，全部节点未过滤组合上界之和最多 128，叶有理数分子/分母最多 4096 bits。先完成拓扑上界准入和全部 witness 兼容编译，随后按实际相容候选数预留根与 enclosure 容量。当前五夹具全局硬帽固定为 20 个组合、18 个提议调用、18 个 enclosure 调用。

点后端每根原有 384 次提议迭代硬界保持不变。当前全轮最多 6,912 次提议迭代，提议后端 H/JVP guard 各最多 450 次；完整 child interval 的 H/JVP guard 各最多 18 次。结合原端点函数调用结构，全轮 Decimal exp 调用上界 8,784、ln 调用上界 8,874、sqrt 调用上界 72。这些为保守硬上界，不冒充实际调用数。

资格 driver 预声明 18 根全部第一轮 guard 通过，故预期提议迭代为零；真实根、guard、端点超越函数、精确矩、区间矩、shadow、冲突和时间均原样保存。其余预声明计数写在 qualify_policy.py 的 expected_work：38 个 point moment atoms、22 个 pair 项、16 次同 child 抵消、11 次零概率 pair 访问、14 个有理 value/tangent shadows。实际不符合时资格失败，不能事后改计数或隐藏已付工作。

科学段 60 秒 SIGALRM，外层进程 70 秒上限、单 CPU affinity、2 GiB 地址空间；本候选纯标准库，不分配云/GPU，不调用模型、native、owner 或 HIA。外层采用 create-only 运行目录、输出和原 stdout/stderr，不自动重试。中断时保留已经发生的 point root、law、enclosure 工作，并明确记录 unfinished point attempts。源前后身份必须一致。

## 7. 复现及发布边界

运行需要完整复制冻结清单中的 14 件文件及 SOURCE_FREEZE.json；基础文件可从既有原 Git 位置按 BASIS_PINS 精确装配，不能以当前 main 的同名文件替代。入口为 qualify_policy.py --freeze-sha256 <本候选完整SHA> --output <新建RESULT.json>，正常单次资格另由经审外层设置资源和 70 秒退出边界。入口支持 -I，并在导入前显式加入自身与 basis 目录。

本协议冻结之前只允许源读取、AST/身份核验和审阅。通过根与独立理论审阅后，才执行这一次 18 根／18 enclosure 资格。所有失败工件、部分计数及输出保留。本实验结果只评估这五个预声明有限策略问题，不把标量策略资格写成已实现全模态内容生成的全局训练或真实条件律校准。

