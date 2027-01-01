# Margin reserve：Root 独立符号审阅

对象为tree5e05a10e9f3783a39147ea56e0c9ec4e90f6c768、主稿blob b09cda4345a78708b52424f23d8355cdde7c8def，15481 B/SHA004c50ca07ffe16fabcd7a37fb7f1ed24c0fee1bc400bb02b9119a313a5c1e50。已全文审阅，未执行数值、读取当前数据选择rho或改变原native88。

独立推导结论与稿件一致：保护零空间投影Pi把方向条件化为Delta1 Pi H=T；ker(HᵀPi H)=ker(Pi H)，所以T在该kernel上为零恰为可达条件。最小范数恢复的行空间与任意齐次解正交，给出唯一最小代表。

每个前缀只抬高目标行的one-hot方向使所有目标—竞争理想差增加rho。目标与竞争误差必须相加；通用充分式为(s−B)rho≥1−m0+A。正/零/负系数分别给下界、恒真假或上界，B<1只是一条便捷充分条件。保护另有aP+bP rho≤1/5000的上界；理想保护等式不令绝对误差斜率消失。

权重RNE的误差与candidate dot、parent dot三项分开，代入绝对乘积和界后得到稿件(9)。zeta=2^-150对应exact RNE；额外F64构造误差必须另加。新rho还须满足有限/overflow/DAZ及实际图条件，旧候选的资格不能直接沿参数族继承。

旧KL锚迁移需要同一parent-native，并保留|D0−qold|。一侧换h8图时不能将另一侧旧Torch也自动当h8。outside原生位值与完整前缀/状态/停止条件仍需明确。

能量交叉项可能为负，稿件正确未称rho单调。固定rho下最小等式更新不等于全部margin不等式或F32空间的全局最优。若未来要最小化固定ray的J，可将−c01/c1投影到已证明的闭可行区间（c1>0）；离散网格另须检查相邻准入点及严格边界，当前稿件没有声称执行此优化。

无必须修复项。下一阶段预先指定rho=1/512只是新的设计候选，尚无数值可行或native通过结论；不会修改margin≥1及保护1/5000门。本审阅仅符号推导，不新增solver/RNE/model/NPZ执行。
