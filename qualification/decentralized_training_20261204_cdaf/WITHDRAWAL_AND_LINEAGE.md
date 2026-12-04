# 来源撤回、父模型影响与在线更新的边界

## 1. 从当前统计量减去某个来源，不等于去掉它的历史影响

以下是固定features、精确实数、无clipping/量化的action-head SUM-ridge命题。
它解释应维护什么来源依赖，不声称原有限精度求解器具有精确实数语义。
令行向量/矩阵方向与现有head一致：

\[
W_t=(T_t+\lambda_tW_{t-1})(S_t+\lambda_tI)^{-1},\qquad
S_t\succeq0,\quad\lambda_t>0.
\]

在后续训练行、features和超参数固定的反事实对照中，父模型的差别传播为

\[
\Delta W_t=\lambda_t\Delta W_{t-1}(S_t+\lambda_tI)^{-1}.
\]

右侧矩阵可逆。因此只要此前差别非零，它在这一步仍非零；有限次这样的更新
不能保证精确消除祖先来源的参数影响。这不是“任何机器遗忘都不可能”的命题：
重建干净父模型、重新训练、另一个有明确遗忘保证的更新规则，都不受此结论排除。

最小例子只用一个bias坐标。初始parent为0，lambda为1，来源A给一行target=1：
更新后parent为1/2。下一代只使用来源B的一行target=0，得到1/4。
这代的S/T已经不包含A；再从当前统计对象删除A，没有可减的行，也不能把1/4变成0。
若先把父模型按“从未用过A”的反事实恢复到0，再使用同一B，结果才是0。

现有源码的目标明确包含到parent的平方距离，RHS也加上parent prior：
[cell_head_ridge.rs at 113391](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge.rs)。
本文只据该实际目标分析依赖；没有把精确数学和Q24输出混为一体。

## 2. 当前代的精确减法何时有用

若两个候选使用同一个未变的parent、同一feature/target law和lambda，并且每个
来源的S/T按原行完整保留，那么在该代从总S/T中减去来源A，重新求解，等价于
从该代剩余原行重建S/T再求解。这是有价值的代数能力。

它并未改变parent及encoder的来历；也没有证明已分发的所有模型副本都删除了
相关影响。特征由另一个曾接触A的encoder产生时，仅处理head的S/T还遗漏了
encoder这条依赖。后续在线数据由旧模型选择时，两个世界的数据本身也可能不同；
上面的线性传播等式特意固定了后续数据，不能扩大成完整交互反事实保证。

## 3. 立即停止使用与证明机器遗忘是两个验收目标

可执行的第一层是来源撤回后，当前owner拒绝继续使用所有仍依赖该来源的工件。
候选的来源集合至少继承父模型的集合，再加入这次更新的来源；encoder、合成目标
和teacher-derived材料的依赖也应在各自真实owner的边界记录。
新dense loader的父/候选dataset继承和每次current withdrawal检查，解决的是
已登记集合内的这层拒绝传播。签名登记的集合仍可能缺失未登记的真实来历；
`training_use_digest`只承诺输入，不能单独证明集合完整、训练确实发生或标签有用。

第二层才是重新发布可使用的干净模型。它需要定义删除目标、干净起点、允许保留
的数据、重建程序和验收误差；保存原重新训练成本与失败尝试，再让真实owner批准
新artifact。不能把“旧artifact被withdrawn”记成“旧参数已无影响”，也不能把
对合作节点的拒绝协议当作对已复制明文权重的远程擦除保证。

## 4. 对持续在线训练接口的具体影响

当前保守profile把parent/candidate绑定到同一个确切current Replay use。它防止
把一个来源许可当作另一个来源的历史许可，但会拒绝frontier/revision变化后的
部分合理更新。扩展时应新增可认证的“冻结cut仍可用于这个新attempt”关系，
并逐个核验父模型和encoder的来源闭包；不能直接删除等值判断。

因此，新增用户给更多Cell提供训练材料与“所有旧祖先影响仍获许可”并不等价。
路由、训练、publication、load与实际effect需要消费各自当前owner的判决，
历史成功receipt仍只说明原操作的事实。网络系统可通过停用、路由绕开、在干净
起点重建来继续服务；不能声称所有撤回都能由一次局部矩阵减法立即解决。

## 5. 可复核的小型精确检查

`verify_withdrawal_lineage.py`用Python Fraction验证上述标量反例、固定parent的
当代减法等价及五步传播等式，保留到`WITHDRAWAL_EXACT_RESULTS.json`。
这三项是数学检查，不执行模型、训练器、teacher、网络或原生测试；不是三个
用户实验，也不替代机器遗忘或撤权系统的端到端验证。
