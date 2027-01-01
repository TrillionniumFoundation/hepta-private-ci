# 原147参数域的状态别名：可证的限制与不能推断的收益

## 结论

实际E6的固定编码器把两个不同历史费用的可达状态映射成逐位相同的49维头部输入（48个hidden加偏置1），legal mask及原完整action scores也相同。在已有first TRAIN world、固定eta=1、调用影子价格1/4的teacher中，一个状态唯一最优为WAIT，另一个唯一最优为SUBMIT_0。任何只修改原w2前三行和b2前三项的确定性模型都无法同时实现两者。

这证明的是指定147坐标域的逐状态表达能力限制。该world的teacher根立即SUBMIT_1，两个见证状态的teacher占用均为0，因此本证据没有证明正的根价值损失，也没有证明引入费用特征能提升端到端收益。它不修改已封存v3，不能成为重调v3菜单或测试的依据。

## 为什么零费用权重不能单独被称为缺陷

原任务源码joint_task.py的q只扣除未来一步的增量费用，已发生的费用在风险中性条件期望中是对所有候选动作相同的沉没成本。历史费用不进入最优选择在该原目标下有数学依据；w1[:,3]全零本身没有证明错误。

当前风险目标不同。固定eta的终端效用含max(fee+loss−eta,0)，历史费用改变尾风险激活区间及风险尺度。若两个费用不同的状态其余决策信息相同，最优排序可能不同。本审计要求真实F64编码相同、legal mask相同、最优动作集合严格不相交，不能把teacher目标数值不同但动作相同误当成策略损失。

## 真实checkpoint与既有数据证据

只读已有FIRST_TRAIN_WORLD.private.json.gz，sha256为47da84d74aa9297f910170787ccc6254ed4f90d53db8cd4612677cafdd9f2bd6；它在v1训练时保存，未新增world、未读取test、未拟合模型。711个physical states、780个augmented states分为436个相同F64 hidden49+mask类，263类有多个节点，其中249类跨physical state。

四个已经固定的价格均有114类目标向量不相同；价格0、1/64、1/16没有发现最优动作冲突。价格1/4有一个严格冲突类：

| 属性 | physical 210 / augmented 219 | physical 218 / augmented 227 |
|---|---:|---:|
| tick / budget | 5 / 0 | 5 / 0 |
| 已付费用 | 约0.3825 | 0.3125 |
| learned posterior | 1208775138959455/2251799813685248 | 同左 |
| 固定terminal winner | SUBMIT_0 | SUBMIT_0 |
| teacher的Q(WAIT)−Q(SUBMIT_0) | +0.015556346346028399 | −0.010206451096804391 |
| teacher唯一最优动作 | WAIT | SUBMIT_0 |
| 原E6动作 | SUBMIT_0 | SUBMIT_0 |
| teacher从根占用 | 0 | 0 |

两个状态只在费用及过去某次请求的source_tick不同，观测时间、观测值、reliability、预算、pending、broken及deadline等相同。旧请求分别在tick2和tick3发出，均在tick4完成；对应read_price为.12与.05。当前任务观测语义是current-at-due，所以相同后验是合理的；历史费用差异仍能影响固定eta风险目标。

见证hidden字节摘要为04b927255dc643322a7975b635f669f2c79583dc311b7821e3617872f099680d。另用原NumpyPolicy.predict对两个真实状态各执行一次，并独立重算represent/hidden各一次，核实缓存phi、原输出、mask逐位一致。所有Q差均以Fraction保存，显示的小数仅便于阅读。

## 不可表示证明

若h(s)=h(s′)逐位相同、合法mask相同，且所有可修改参数仅是共同线性头的w2/b2，则任意保存后的F64参数都会对两状态执行相同的矩阵乘法与偏置加法。受保护belief/terminal输出也相同，固定first-argmax必然返回相同动作。本见证两个teacher的唯一最优动作不同，因此任何该支持集内的修改都至少不能在一个见证状态达到teacher最优。扩大同一147域的半径、继续优化同一二次代理或增加Adam步数均不能消除这个身份约束。

这只支持WSP规划器返回“在该编辑支持集内无法完整实现指定状态目标”，不支持宣称整个模型或NDU根目标不可提升。若未来要解决该限制，需要另行预注册允许改变状态编码/读取费用的编辑域，并先明确是否允许改变受保护的belief和terminal路径；不能把新增残差输入或decoder替换称为原147参数修复。

## 工件与成本

- audit_head147_alias.py及HEAD147_TRAIN_ALIAS_AUDIT.json：既有图的精确分组和四价格teacher审计，0 Actor、0 fit、0新world，CPU约0.301秒。
- qualify_head147_alias_witness.py及HEAD147_FEE_ALIAS_WITNESS.json：2次原Actor、2次额外representation、精确排序和零占用核验，0 fit、0新world，CPU约0.204秒。
- 此分析独立于v3拟合/选择/测试；没有修改冻结源、候选、菜单或种子。
