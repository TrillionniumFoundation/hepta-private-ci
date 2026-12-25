# Bellman support v1：固定对偶价格的真实价值恢复

原active-support失败是对偶上界势的正松弛。此次沿用同一396节点/437边费用与公共历史DAG、同一eta=1、同一研究J和原276阈值账本；不换世界，不调价格菜单。

## 两阶段有限算法

唯一lambda0=5+u_hinge来自原eta1保存dual。逆拓扑精确算V=max_a Q。终止Q=E[R-lambda(-R-1)+]-c，continuation Q=-c+sum P V_child。R已含环境累计fee，c=1/100是另列的每次调用价格，包括终止。保存396个V和无约束最优动作表，逐1453行动验证Bellman上界、被选行动等式及最小索引tie。

候选仅一份：非根用真实V的greedy，根只在原合法continuation中选最大。无约束表仅作价值证书，不能作为第二候选挑选。候选完整表先落盘，随后数值使用secondary。同旧完整表逐字相等可复用旧PMF；否则最多两次新的固定策略联合(R,N) PMF。两law执行同一表。

记a=E[R]-cE[N]，h=E[(-R-1)+]。safe的h为0。唯一q=(C-1)/(20h_B)，lambda*=(a_B-a_safe)/h_B。仅h_B>0、q在[0,1]、lambda*>=5、连续混合通过原三预算时追加最多一次lambda*精确DP。若lambda*=lambda0，复用已保存V与证书而不再DP。

B(lambda*)=max_pi E[R-cN-lambda*H]给eta1上界
B+(lambda*-5)(C-1)/20-1/4。
只有B恰等于Safe/B共同支持线、实际J等于该界、硬预算通过，才可称eta1闭合。全eta上界取max(safeJ,min(old_eta1_upper,new_eta1_upper))，其余275项保留原完整账本。正gap必须报告，不按容差或再次改lambda处理。

## 全theta和机器域

连续q及唯一Q48向下格点都事先声明。沿原有限CDF切点规则覆盖共同theta闭区间，并同时验证候选/E6的风险包络和四门；不能仅由端点law通过推出混合通过。known-law上界也是未知law共同策略的上界，只有全theta可行且worst J恰达此界才能称稳健闭合。

Q32仍仅原外向数值诊断，本阶段不增加余量优化、不签发native owner权限。该控制器是架构扩域，不是原神经头147/159球内修复。

## 工件总界与预算

根tick0，每条continuation恰增加tick1，故含终止的N=terminal tick+1。每节点仅有(-fee,N),(1-fee,N),(-1-fee,N)三个可能终止联合原子；396节点总并集至多1188，所有新/复用PMF必须属于该集合。该界没有删减原策略类。

每law保留4个PMF槽，每槽500原子、共同分母8192字节，每原子至多8238字节。两law总上界2*(4*8216+1188*8238)=19639216字节。两个价格共4值槽上界12983336字节，8CDF槽18579840字节，决策1060000字节、2主JSON各1MiB、资格65536、输入绑定131072、3表1188字节。加最大待写4127216和4*65536日志，总小于64MiB；单件小于4MiB。程序保留实际总量/单件守门，失败不能升级completed。

最多2DP、2PMF、每价格1453局部检查、1候选。原30/35CPU、40秒内部alarm、45秒子wall、1GiB、单核和128MiB空闲门不变。7组解析资格（原6+一个supersolution反例）与4拒绝先于实际数据数值；所有未完成范围和条件未生产槽保留。
