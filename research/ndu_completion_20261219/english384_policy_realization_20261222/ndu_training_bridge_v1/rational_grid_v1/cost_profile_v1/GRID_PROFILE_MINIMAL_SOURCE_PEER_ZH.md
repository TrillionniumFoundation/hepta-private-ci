# Grid 成本 profile 最小源独立审阅
## 结论与范围
固定入口 2d99db74cad77d264c4c6eec25d686e67fb76693，73934 B，SHA256 1759c9eb4083afa7398de1d53cfe23f460c9356f73c8594bb68c0f03c91398f2。完整读取 9 成员，新 value 173 行、FW 312 行、arithmetic 191 行、接口、四个手推例、完整父源与6-hunk patch。仅源码和符号审阅，未调用 solver/checker/actor/Reader/flow/H/编译器，未改普通 ref。
本限定范围未见新的确定阻断，不要求修改冻结源码。作者原静态检查记录不是本审阅的运行结果；未另取依赖表所列理论后继全文，不冒称已独立审完它。

## 1. 固定费用与舍入下界
在已固定且有效的统计前件下，E[Ybar]=g，||Ybar||≤B，||e||≤rho，mlo≤||g||²≤mhi，||g||≤Rg。原光滑界给
Delta=eta(mlo-LB rho)-L eta²[sum A_i/q_i+(n-1)mhi]/(2n)-Rg rho-Lrho²/2。
故 r=mlo-LB rho、C0=Rg rho+Lrho²/2 正确；B 必须统一覆盖全部允许 q 和新 batch。
输入 c 是每样本 bar c，内部 c_i=bar c_i+k0/n。sum q=1 给 n c·q=k0+n bar c·q，固定费用只计一次；派生系数走内部有理算术，没有重新受外部32位输入帽截断。
若真实条件期望成本 Ctrue>0 且不超过 Cupper，Delta≥0 时 E[下降]/Ctrue≥Delta/Cupper。负 Delta 不具有此除以上界方向，故负 active 仅是搜索代理；源码已保留此限制。若成本随机，应明确这里是期望下降/期望成本，不是 E[下降/成本] 或逐次成本界。

## 2. 映射、凹性和梯度
C=c·q，H=1/C，t_i=c_i q_i/C，z=eta H，q_i=t_i/(c_i H)。
floor-simplex 顶点 q^j=l+(1-sum l)e_j 的映像恰是 T 的顶点凸包：q=sum alpha_j q^j 时 t=sum(alpha_j C_j/C)t^j；反向 t=sum beta_j t^j 时 q=sum(beta_j H_j/H)q^j。新权重均归一非负，有限顶点 oracle 合法。
设 B_i=A_i c_i、D=(n-1)mhi、F=sum B_i/t_i+D/H，则 F=C(sum A_i/q_i+D)。a=r/n、b=L/(2n²)、kappa=C0/n 给
Psi=a z-b z²F-kappa H=Delta/(k0+n bar c·q)。
z²/t_i 和 z²/H 是凸 perspective，所以联合 Psi 凹。z∈[0,eta_max H(t)] 是凸约束；profile hypograph 由联合 hypograph 投影得到，profile 凹。不能据此说 max(0,profile) 凹；代码没有这样做。
固定 z 的梯度为
g_ti=bz²(B_i/t_i²+D d_i/H²)-kappa d_i，
g_z=a-2bzF。
源码各项及符号一致。

## 3. cap、零曲率及 no-op
r>0、LF>0 时 z*=min(eta_max H,rn/(LF))。上 cap 的 profile 梯度为 g_t+eta_max d g_z，interior g_z=0，交界也为0。eta_max=0 时附加项自动为0。
r>0、LF=0 取上 cap，不除零。L=0 与 F=0 标签分别保留；这种系数代数可准入并不证明其统计可实现性，coefficient_bounds_verified=false 正确保留外部前件。
r≤0 时 z=0，active profile=-kappa H，其梯度为 g_t，不能加负 cap multiplier。FW 完整输入准入后可直接用所有 active≤0 的证明选择 no-op，0 profile attempts/空 history/analytic_no_op 都诚实。
active eta=0 通常为-C0H/n，不是实际不采样、不更新的 no-op=0。严格 >0 才替换 baseline，零 active 仍保留 no-op。r=0、L=0、F=0、C0=0 的交叉退化没有新增无效除法。代理无正保证不代表任务不可学习。

## 4. 全局上下界、缓存与失败前缀
凹性给 activeUpper=p+max_j g·(t^j-t)；并入独立 no-op 的上界为 max(0,activeUpper)。所有接纳 upper 取最小、所有正 active 与0取最大仍形成有效区间。
若 union gap 尚正，则 active gap 必正：active gap=0 时 activeUpper=p，而本轮 incumbent 已不小于 p 或0，便已收敛。因此旧正 ascent-direction 断言在负 active 当前点仍成立。
pending profile、oracle、proposed bounds 先保存；history 字节门通过后才一起提交 incumbent/上下界/last_complete。预算中断不把未接纳 proposed 上界冒作正式结果；尚无上界保持null。
父子 returnedProfile 至 lineSearch 的8402字符片段精确相同。缓存限同一次solve、前一迭代、同完整objective、同t与同顶点方向；换点会miss。沿仿射t重新profile z的导数二分及current/low/high/standard比较，保留不低于current和gamma=2/(k+2)的保护。
6-hunk/+26−9派生仅入口/schema/error/factory、作用域、r≤0、active_upper和strict incumbent，没有改变原线搜索语义。

## 5. 有界性
硬帽8次更新意味着至多9次iteration profile；最多8次line search、96次二分，每次至多右端点1+二分12+标准步1，即112 trial，总profile attempts≤121。提前终止/缓存可减少。
history默认262144、硬帽1048576字节只计接纳history，不是全返回JSON帽；pending/cache/ledger另占空间。未来outer不能据此声称整个result≤1MiB。
原算术帽：外部24字符与32位分子分母；约分后2048位、中间4097位；600000次计量构造/比较、4000000 gcd步。超过未约分中间界可诚实BudgetStop，不保证所有32位输入均完成。operations不是机器指令或墙钟保证。当前路径不用sqrt。
无新的独立grid checker/执行request；旧warm checker不能直接复用为认识no-op和负active语义的资格。

## 6. 手推例
四例均仅代数核对，未运行。
1. c=2、r=61/16、C0=65/512、H=1/2、z=1/8、F=8；Delta359/512、Psi359/1024，gradient(-1/1024,45/16)，profilegradient359/1024，和原期望一致。
2. r=-1/8、C0=17/128，active max=-17/128，no-op0，0profile分支一致。
3. r=1/2、C0=5/8，active eta1/2值-1/2，active eta0值-5/8，no-op0正确。
4. L=0时profile=H/4，gradient(1/4,1/12)，初值1/8/gap1/12；q=(9/10,1/10)、H5/6、eta1/2、最优5/24一致。
四例不构成所有边界或预算退出的实测，不新增运行来修饰源审结论。

## 7. 对实际训练和NDU的限制
源码只优化固定系数下的保守代理，不生成参数、不验证实际舍入/原C/clip headroom/8Reader/selector/风险/NDU。统计界、条件iid、pilot与batch时序、统一B、实际成本正性均仍是事实前件。
q是训练组抽样分配，不是输出动作或输出质量概率。正代理界只在原前件下给训练目标下降保证，不能从utility或训练loss推出逐输出risk。
状态：源码审阅完成，未见确定阻断；0新solver/checker/actor/H/编译，actual仍null。