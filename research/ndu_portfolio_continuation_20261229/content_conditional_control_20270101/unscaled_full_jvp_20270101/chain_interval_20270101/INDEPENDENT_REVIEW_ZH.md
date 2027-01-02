# 固定策略区间链：独立审阅及实际读回

## 固定对象与结论

最终冻结 SOURCE_FREEZE.json 为1375 B，SHA256=62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50；9件源合计59642 B。实际 RESULT.json 为129365 B，SHA256=72c117c800d1f5bd298f0de03f51ca8665eae98c8c44a72bbb0b5e627433d67c。

独审全文读取四个新 Py、完整证明与执行协议，并核三份 c767 算术/参数 basis。冻结前指出 elapsed 起点与隔离模式导入路径两处小问题，最终仅按约定修复。最终9件逐SHA匹配，三核心没有数学变更。未发现剩余数学或实现阻断。

独立读回脚本 read_chain_original.py 未导入候选求解器，只使用保存的原件、Fraction 和文件摘要进行76项验证；所有检查通过，0新H或JVP数值评估、0逆根、0模型。INDEPENDENT_READBACK.json 为10700 B，SHA256=3cc92fa2172ff9bd2fa5e4328985fc17e80dbcd5e8b97a17a7c17d1b7545c5bb。76项是原件的有限连接/算术复核，不是重新执行资格或全参数域测试。

## 包含归纳为什么成立

各层接收子节点价值 U 和同一参数方向的导数 Z 区间。概率及其方向精确满足 sum(p)=1、sum(dp)=0；每个事件费只减一次，Euler hq 和 dhq+h dq 均保留。成对方差 v=Σ(i<j)p_i p_j(y_i−y_j)^2 及其有符号方向公式正确；跨0的平方下界为0，同child仅符号消除共同 U/Z，保留不同mark费用。p=0 的 mark 没有被删除，因为 dp 可非零。

动作 RHS 的区间与稳定 H 的向外残差，经 H'≥m≥1 给出真实根 U；再用子区间、父 U 构造 N/D 得到父 Z。与全局根界相交是有效收缩。各层均传递完整区间而非 midpoint，故从声明叶区间向后归纳，最终包含的是这条固定策略链的真实实数 value/JVP，而不只是给定F64 child点的单节点结果。

## 实际原件核对

三期两状态共6节点，每一层 children 与前一层输出 U/Z 的Decimal字符串逐字相等，首层 children 与叶记录相等；18个mark净值和方向区间覆盖由完整child盒减fee/dfee得到的边界。最终根区间与最后一层state0输出逐字一致。

6节点加零率边界共7个接受。全部 value/JVP 误差上界、向下容差和原 2^-45/2^-42 门的有理关系成立，父根非正、D下界严格正。合法宽child案例被 parent_value_error_gate 拒绝，确有误差超门、H guard=1、JVP guard=0，没有未通过value门却继续认证导数。

零率 q=0、dq=1 案例保留非零方差方向项；用原F64词的精确有理值独立重算闭式 dμ−β dv/2，与记录一致并被Z包含。同child随机费用的 v=p(1−p)κ² 和 dv=2p(1−p)κ dκ 闭式也在原区间内；跨0平方案例为 [0,1/16]。这些复核没有计算 H 逆根。

实际账目：10次law、8次node enclosure=7接受+1预期拒绝，22个成对项、8次同child消元、2次零概率pair、188次word转换、36次child盒检查；8 H guards、7 JVP guards、30 exp、46 ln、12 sqrt。逐案例整型计数合计等于总账。0意外准入拒绝、0算术失败、0中断；源及两个输入前后身份相同。原件内部elapsed为0.08338195500255097秒；law/node/node_call时间有重叠，不能相加成总墙钟。外层过程时间不由本独审另行推算。

原件记录0新point-proposal inverse、0新reference inverse、0模型/native/owner/HIA。这不等于零数值工作：上述8次包围及15个H/JVP guards、初等函数均已计入。

## 资格的界限

原三期方向已给两侧 |t|≤1/16 的合法邻域，总horizon固定；零rate边界只给右侧 t∈[0,1/16]。旧Decimal80与差分数据仅作诊断，没有被升级为严格区间真值。区间宽度是算术及输入不确定性的外包围，不作为额外随机样本加入NDU方差。

结论限定于给定有限条件律、固定策略和叶区间。它不认证条件律统计校准、控制argmax可微性、全局Bellman最优或实际多模态能力。若下一步将单个branch JVP称作optimal JVP，还需动作间隔/精确并列及完整控制目标的独立证明；本次冻结没有作该升级。
