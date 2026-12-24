# 全局 CE 与上下文风险惩罚的精确分解

本件从三组已经保存、经后继只读复核的真实端点结果继续定位全局收益小的原因。只对现有向外舍入区间做有理数运算，不执行新模型、梯度、LP、指数或对数。

## 固定上下文分布下的恒等式

令 p 为固定上下文分布；当前每一前后模型对使用同一训练域512个ID，p_i=1/512。令条件CE为 C_i，风险系数 gamma=5：

J=-log(sum_i p_i exp(-gamma C_i))/gamma；
Z=sum_i p_i exp(-gamma C_i)，w_i=p_i exp(-gamma C_i)/Z。

p_i>0、C_i有限时，log(p_i/w_i)=gamma(C_i-J)。对 p 求期望，得到

Pi=E_p[C]-J=KL(p||w)/gamma >= 0；
delta J=delta E_p[C]-delta Pi；
delta KL(p||w)=gamma delta Pi。

非负性也直接来自 Jensen。一般 p_i=0 的项按0处理，当前均匀分布没有该边界。恒等式适用于此指数 CE 特例，不推广成一般递归 NDU 的无条件定理。w 仅是价值的风险倾斜权重，不能替代物理 q+ 概率计算真实 MAC。

## 保存区间的计算

若条件CE均值增益为 [mL,mH]/2^160，全局CE增益为 [jL,jH]/2^160，则
delta Pi 属于 [mL-jH,mH-jL]/2^160。
mL>0 时，惩罚消耗的平均增益比例属于 [(mL-jH)/mH,(mH-jL)/mL]。

此包含关系允许两个区间相关，不假设独立。代码保存精确整数和 Fraction 分数。显示近似不得参与判定。还逐一检查保存 root gain 与 candidate/baseline root 区间相减完全一致。

## 对方法的影响

全局目标允许多数条件CE下降而全局CE上升，不能用改善上下文数量投票替代目标。平均条件CE改善也不能替代全局CE接受门；改善在输入间的分布会改变 Pi。

下一阶段扩展控制参数仍优化原全局目标，报告平均条件CE、delta Pi、条件退化分布和原五门。若扩块只把改善集中到部分输入，全局净收益仍可能受风险惩罚限制。这里不新增逐点接受门，不断言扩块必胜，不授予训练域候选部署资格。

## 原始证据和边界

固定 root_acceptance.py 的 RootAcceptance.add/finish 混合所有512行实际指数矩，再求全局CE；条件CE均值增益另存。row_metrics.py 的 interval_score 使用 exp(-5 reward)。INPUTS.json 绑定这两个源码和三份 SUMMARY 的全量字节。

原科学外层H退出1的晚期文件数错误保留；后继只读保留验证H退出0。新诊断不改写原结局，也不从 SUMMARY 假称重建每个真实模型端点。

源码和5份输入前后全文核同。总读盘上限1MiB，单件128KiB，工作10秒，最终输出15秒；外层H30秒、256MiB、100%CPU；stdout最多64KiB。错误时不能输出 complete=true。没有网络、音视频生成、训练或生产发布。
