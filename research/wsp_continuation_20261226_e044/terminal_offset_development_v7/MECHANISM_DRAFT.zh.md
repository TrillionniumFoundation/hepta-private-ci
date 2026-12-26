# 原Belief共同terminal offset：零拟合结构诊断草案

状态：0运行。不是原权重编辑，不修改原checkpoint，不宣称改善J。这是下一份独立协议的最小decoder结构对照；不得写入或重评价v6。

## 已有方法与本对照的差异

旧159/4287及risk_graph.py已含rho/A解析terminal shift，本稿没有发明新风险公式。区别是严格保留原Actor的p_Belief和三个continuation分数，只改两个terminal的共同offset；不换成learned-law posterior，不增加12个可训练risk系数，不拟合新头。目的在于确认原反对称decoder是否挡住有价值的STOP，不以换名重复旧实验。

## 精确结构

令c为原physical state保存的F64 charges，固定eta，u_eta(r)=r−5(−r−eta)_+。定义

\[
u_-=u_\eta(-1-c),\quad u_0=u_\eta(-c),\quad u_+=u_\eta(1-c),
\]
\[
A=(u_+-u_-)/2,\qquad m=[(u_++u_-)/2-u_0]/A.
\]

有1≤A≤6、−5/7≤m≤0。以原网络概率p为代理belief，两terminal的归一相对STOP utility恰为m−(2p−1)、m+(2p−1)。当前终止调用成本相同，在这个相对比较中抵消。它不把原continuation分数自动校准到该效用单位。

范围也可分段核：令x=c−eta，x≤−1或x≥1时m=0；−1<x≤0时rho=5(x+1)/2、A=1+rho；0<x<1时rho=5(1−x)/2、A=1+5(x+1)/2。因此rho/A最大为5/7。

m=0时完整六分数字应与原decoder逐位一致；disabled也原样返回。m<0可使STOP超过两terminal，但若合法continuation仍为正，STOP仍不会胜出。因此没有calls不增保证，terminal降低甚至可能增加继续调用。需要完整新候选可达图/原J验证。

风险utility使用原p，不是评价器后验；不可泄漏independent law。c必须是原physical charges，不能拿增广图的精确fee偷偷增加网络可见信息。eta菜单及选择规则须在新协议固定，只允许TRAIN信息。

## F64合同与terminal内部次序

程序从实际F64 p/c转Fraction计算表达式，最后每terminal一次RN到F64。不是先舍入m再加到已舍入旧分数。Belief与continuation原字直接复用，没有第二次网络前向或改变BLAS顺序。

原p是[0,1]的F64，p≠1/2时|z|=|2p−1|≥2^-53。两理想terminal相差2|z|。若|z|≤1/4，两者绝对值均小于5/7+1/4=27/28，单次RN绝对误差≤2^-54，故舍入后的差仍严格同号。若|z|>1/4，理想差>1/2；全范围在[−12/7,1]，两项误差之和≤2^-52，同样不会反转。p=1/2时两表达式相同，固定最低索引tie。因此声明的这次RN实现保持Call/Put内部首argmax；不能泛称任意F64加法实现都具有该性质。

这不保证六动作整体次序，也不保证目标law下p准确。源码仍逐状态检查terminal次序，失败拒绝，不以理想数学替代执行事实。原Actor/source/状态/参数身份必须由未来评价器绑定；本纯函数不能自行认证传入分数真实来自模型。

## 与eta门分开诊断

旧baseline eta0门仅充分。新eta必须补足J0−F_eta(pi0)后，才可用候选自身占用恒等式证明全局J改进；也可直接从完整pooled PMF计算J。root的一态p=.6例，原m=0时STOP不能赢；eta=0给m=−5/7，可恢复STOP，而旧eta0=1门仍拒绝这个真正更好的策略。

原decoder/共同offset与旧单eta门/补足slack的全局门应独立记录。旧反链接口已具eta slack/有限atom展开，本诊断不把eta sweep说成新发明。现仅提供纯程序定义，没有生成eta菜单、读取模型/world、拟合或运行质量试验。下一步功能资格应绑定root反例与新门，再独立预注册真实新数据预算。
