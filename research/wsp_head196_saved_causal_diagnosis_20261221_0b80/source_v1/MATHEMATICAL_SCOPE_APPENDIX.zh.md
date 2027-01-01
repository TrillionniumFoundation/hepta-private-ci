# 保存工件诊断的数学范围补充（静态，未执行数据计算）

## 首个动作分歧

固定同一个完整有限DAG状态空间、根、合法动作、转移核、支付和费用。父策略为 E6，候选为 pi，D为两者动作不同的状态集，T为第一次进入D的时刻。T前两者动作相同，前缀概率和已付费用相同；给定首次分歧完整状态s，未来价值是已保存V_pi(s)与V_E6(s)。未进入D即结束的轨迹收益相同。因此
Delta V(root) = sum_s P(T hits s) [V_pi(s)−V_E6(s)].
既有complete_pmf的unhit初始root=1，遇changed状态记录firsthit并清零，再沿候选边传播；首次分歧前候选边就是父边。前缀费用即使因路径不同，仍逐共同前缀相消。
可分别用于legacy/canonical，但每次两边必须使用同一奖励语义。当前firsthit基于E6，不能直接替换为R3。Delta V(s)包括后续整个候选策略，不能全部归因于这个即时动作；CVaR不具备相同线性分解。
任何身份失败必须先保存原精确项、结果和源pins的完整见证，再以失败终止；不调容差。

## Own-C占用regret

在已核own-C=learned的同一legacy图，g_pi(s)=V*(s)−Q*(s,pi(s))>=0。有限DAG望远镜展开给
V*(root)−V_pi(root)=sum_s occupancy_pi(s)g_pi(s).
候选-父根差等于父regret减候选regret。按实际选中动作{0,4,5}/{1,2,3}分terminal/continuation；费用已在Q*中，不能重复扣费。R3作为同图任意合法策略也可使用此式；independent law及不同canonical奖励不能套用own-C最优性。

## 表示别名

head_common.out8表明，六Q来自固定W2/b2作用于H48，再经固定sigmoid和[0,q1,q2,q3,1−2p,2p−1]读出。确定性部署合同下，相同H48原字、合法mask和所有额外动态读出输入必然产生同一动作；若实际源码增加动态输入必须一起纳入key。
同输入组teacher全最优集合的交集为空，则任何该固定确定性末层不能在组内每个状态同时teacher-optimal。检查完整集合交，不能用两两相交代替；按固定顺序消去六动作可保留至多六状态的空交见证。用完整原字比对，不只比较hash。
这只限制固定H表示/读出。不能外推改变W1/核心、增加路由/记忆或每world换参数的策略。冲突状态可能root不可达，因此全状态teacher-optimal不可能不推出根收益必降；root关联需另看保存occupation/firsthit。没有别名冲突也不能证明可表示。

## Q误差与argmax

a是候选合法选中动作，b是teacher最优动作。Qhat(a)>=Qhat(b)，若a非最优，则e=Qhat−Q*满足
e(a)−e(b)>=Q*(b)−Q*(a)>0.
保存六Q与exact teacher Q直接给同状态见证。若所有合法Q误差都严格小于最佳与最佳非最优动作差的一半，argmax必在teacher全最优集合内。平均四头MSE不保证该逐状态margin条件，也不控制occupation加权regret。三个Q加logit损失不能直接当六Q无穷范数界；保留clipping/sigmoid/算序边界。

## 有条件的非负价格支配

只考虑已明确的仿射平均目标 J=E[V]−kappa E[calls]−c_edit/N，其中同一kappa>=0，新增编辑成本c_edit>=0，复用次数N>0，父的新增编辑成本为0。若某固定cohort/law保存的Delta E[V]<0且Delta E[calls]>0，则
Delta J=Delta E[V]−kappa Delta E[calls]−c_edit/N <= Delta E[V] <0.
因此任何非负调用价格和新增编辑成本都不能挽救该仿射目标。已保存的联合候选两law总体均满足对应符号；实际诊断将从原exact字符串核符号与身份，而不使用显示值。
这不是全部NDU：不同效用、风险项、不同策略单次价格、其它贡献或不同cohort/部署分布需各自合同，不能由该式一概排除。

## 状态

本文件只有证明/边界。0模型、数据计算、新优化；当前只获源码与manifest准备授权，科学执行仍待精确包审阅。
