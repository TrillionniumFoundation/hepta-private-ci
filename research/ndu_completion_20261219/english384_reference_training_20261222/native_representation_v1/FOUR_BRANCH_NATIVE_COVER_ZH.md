# 从 native 四点障碍到四分支覆盖上界

日期：2026-12-22（America/New_York）。本稿定义下一次有界 oracle 的策略类；没有新增 oracle、fit、模型或H实际。

## 1. 四个分支

原四点策略目标为 \(t=(1,2,2,1)\)，对应公开key \(k=(223,222,233,232)\)。在相同 queried 程序、共同EP11起点、完整费用、同一根law与风险预算下，定义
\[
 {\cal B}_i=\{\pi\in{\cal P}_{\rm table}:
       \pi(k_i)\ne t_i,\ R^\pi\le(10,11)/64\}.
\]
分支只是禁止一个原目标，其他合法动作均保留：

| key | 禁止slot | 搜索保留slots |
|---|---:|---|
| 223 | 1 | 0,2,3 |
| 222 | 2 | 0,1,3 |
| 233 | 2 | 0,1,3 |
| 232 | 1 | 0,2,3 |

这与只强制1↔2反转不同；后者遗漏slot0/3，不能覆盖原native类。

Root已从原图遍历全部32个queried roots到首次choice，共64质量。四key分别为gid1471/1545/1610/1650，由root1470/1544/1609/1649的一段强制router到达；每个质量2/64、history为空、t=1、四legal全true，输入与原capsule逐word一致。共同两前缀中没有控制选择。

## 2. 覆盖定理

令 \({\cal P}_{\rm native}\) 为原固定encoder/公开输入、独立两侧head、原clip/selector及完整合法程序下的参数化策略类。已证native四点矩形矛盾说明任何 \(\pi\in{\cal P}_{\rm native}\) 至少有一个 \(\pi(k_i)\ne t_i\)。故对风险可行部分，
\[
 {\cal P}_{\rm native}^{B}\subseteq\bigcup_{i=1}^{4}{\cal B}_i.
\]
若每支的有效上界 \(U_i\ge\sup_{\pi\in{\cal B}_i}V^\pi\)，则
\[
 V_{\rm native}^{*}\le\max_{i=1}^4\sup_{{\cal B}_i}V^\pi
                      \le\max_{i=1}^4 U_i .                 \tag{1}
\]
重叠的分支不影响式(1)。这里取max，不求和、不平均，也没有在线免费路由或重新抽取偏好。

## 3. 实现合同

搜索只改变适配图中的动作菜单子集。原800输入、原legal4、canonical public key、转移、时长、held-P、终端和风险均不改；运行时actor仍用原legal4判断最高与平局。

按完整canonical key对其所有图别名一致禁止目标，不能以audit id或隐藏world实施策略。分支得到的policy只需在该限制图的结构闭包上完整，但任何后续native实化必须按原输入/选择器及完整程序核验，不得拿删动作后的mask伪造成功。

每分支使用独立原4096-flow meter，四支总额明示≤16384；kernel/指数实现不改。work_limit仍是未解；合法全局upper可进入式(1)，未准入、缺失或未知upper的分支不可忽略。

四个被禁目标均为1/2，原全部slot0 seed原则上仍合法；使用前须逐key核菜单、完整公开一致性和原风险。它是付费charged LR程序，不是free cheap。seed_by_gid=None只是不传外部seed；原核仍自动评估每个公共key的sorted allowed首项。四支保留0，其内部seed仍走charged LR，四次计算均包含在各自4096原meter内。不能写成0内部seed、免费lower或额外重跑baseline。

## 4. 候选不等于参数实现

任一分支table lower只能证明该表类中的可行值。它不是native lower，须先经完整表示检查、原参数域、typed导出和真实reader。新表的可达key数、根slot0/3和算术预算可能改变，不能沿用旧88-key或二分类门合同。

如果某返回表仍出现另一个可证明的native障碍，可在该分支继续划分并保留未解分支upper，形成覆盖原类的分支搜索。搜索如何停止、总预算和完整候选验证需另行冻结；本稿没有声明已求出原native精确最优参数。
