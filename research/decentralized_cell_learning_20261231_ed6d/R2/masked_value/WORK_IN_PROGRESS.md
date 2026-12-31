# 未完成研究切片：恢复点

仅 `masked_value_reference.py` 已写入，尚未执行或验证，不是生产 Rust 修改。原 f564 consumer 的控制面恢复，先继续该原 job；本目录的数学控制待续，资格独立。

已实现：不可变声明合同（冻结表示、feature/outcome单位、action顺序、ridge及每action先验）；每action selected/observed count、Gram、RHS、target_energy；缺失outcome不更新数值统计但保留去重ID；同合同不相交分片相加；求解时只加一次先验；无观测action返回 weights=None/unlearned；绝对SSE与带prior目标。

待写并运行的仅标准库 Fraction 控制：

1. h=1，100行：A90次reward1，B10次reward2；ridge=1/prior0。正确 A=90/91、B=20/11（B>A）；错误零填充共享Gram100得A=90/101、B=20/101（A>B）；声明第三个C无观测，不得排名。
2. d=2，h=(1,x)，actions A/B/C，ridge=3/2；priors A=(1/3,-1/2)、B=(-1/4,2/3)、C=(2,-1)。依次行：(A,-2,-1),(B,-1,3),(A,0,1),(B,1,-1),(A,3,4),(B,2,-5/2),(A,-1,0),(A,5,None),(C,1,None)。ID affine-0..8；按index%3分片。核对6种合并次序、结合律、空分片；集中和合并统计/解/原始行残差目标逐Fraction完全相等。正确A=(9/11,53/62)，B=(151/476,-137/119)，C无已学习系数。把每片已加prior的normal equations相加会重复3次prior，解应与正确结果不同。
3. 同action一条None一条观察到0，prior3/ridge1：仅0行更新Gram，正确权重3/2；只有None的action仍unlearned，保留selected_count。
4. target energy反例：h=1两行，targets(0,2)与(1,1)具有相同Gram2/RHS2/count2/解2/3，但energy4与2，完整目标8/3与2/3，相差2。
5. 拒绝：分片内重复、跨分片重叠、缺失outcome的ID重放、同ID换target；representation/feature unit/outcome unit/prior/ridge/action order/width不符；未知action、错误feature width、float输入。合并不修改输入对象。

方法说明必须保留：只观察被选action的reward时，mask不是全量one-hot标签。E[epsilon|h,a]=0、条件覆盖/满秩及模型假设才允许讨论条件价值；若outcome缺失带选择性，还需E[epsilon|h,a,M=1]=0或相关缺失机制假设。lambda>0的ridge存在偏差，本参考没有逆倾向修正、无因果/无偏/用户收益声明。ID和声明合同不能认证实际轨迹来源、用户授权或冻结编码器执行；修改/撤回需另外的版本化重建协议。只运行公开合成标准库控制，不读官方test或执行模型/BP。
