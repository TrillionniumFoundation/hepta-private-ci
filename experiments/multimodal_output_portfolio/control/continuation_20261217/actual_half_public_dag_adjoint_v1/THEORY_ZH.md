# 真实半步公共 DAG 的有限 NDU 伴随核验

## 范围

固定正常接收的 half checkpoint d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。它仍79/96、thetaF=null。本任务不生成theta、不运行神经模型/VJP/codec/LP，也不重放恢复器。只对已有真实叶Q32、实际公共分组和保存actor概率调用既有有限NDU/bridge数值函数，并用独立有理包围及固定方向差分验证数学链。

旧功能结果f0410067a2c35e3d4ed4927e650552e8c97e4ffa已有三组24参数合成Jacobian测试、floor-mixture反证和重复DAG/零边界测试：8项中6通过、两项Torch跳过。本任务复用这些结果，不重复toy；它补充的是真实half八context/公共alias/584终点的完整数据覆盖。它仍不证明827123参数模型的同theta目标VJP。

## 固定来源及免除重复解码

原half assessment597b3e1505a583a5c0638d0ac4e23f4a35e1c091（1254532B，SHA826094fea13724d208c3c8ac49bb0ab89b9ae860c54383a03a34832397e4aa4a）包含逐节点权重、值、Q80逆根证书及72物理actor字。独立RATIONAL03e118c64fdb68a0e392672ca1f313d9f0a10325与STRUCTURE16de0db489b91501bc90c01703c38a9b660d1355提供重新解码后的四叶质量、三law概率、全cohort字面分组；RESULT15ffd5ca...和ROOT42e44bf...绑定其正常来源。

仅读这些正常报告，不读八个zip、不重新codec解码。重新检查half八档案身份、每个原actor F32字的精确归一、Hamilton/fine计数及每条73叶law与独立接收概率相等。公共别名成员从独立STRUCTURE核对；相同public actor的概率字再次比较。公共字节真实等价性继承此前独立接收，不能称这次又解码证明了它。

四质量重建g=sum/8+min/2，按原深度费10/64、15/64、19/64仅扣一次并ties-even到Q32；逐叶与原local证书值相等。模型target、encoder和payload不会被访问；这里不对joint min求导。

## 九个真实固定图

按三law×三profile固定9case。每case恰8个根、56个child public class、584个物理终点；加一个mean虚拟根，共649个节点、65个branch、648条edge。global虚拟根始终F=id、alpha=0、八权重1/8，不再施加第三次implicit变换。

原profile保持：
mean alpha0/F=id；
MV alpha1/4/F=id；
implicit alpha1/4，F(u)=9u/8+u³/64。

原Q80证书不重求根：以原数据重算局部mean、variance、RHS，验保存lo/hi的cubic两端、同一GRID=2^80和≤1格宽；精确等根允许lo=hi。根的两个证书分别消费所有child下端与上端，得真实root包围。全局区间逐字对照原assessment及独立RATIONAL。零新的exact inverse search；旧binary64 core的固定96上限反解会在本次函数核验中执行，不能把它记成零数值求值。

## 独立有理梯度包围

局部x_i在已证区间内，p_i=w_i/W固定、alpha≥0、F'正：
\[
 A_i=\frac{p_i[1-2\alpha(x_i-\mu)]}{a+3bu^2},\qquad
 B_i=\frac{(x_i-\mu)-\alpha[(x_i-\mu)^2-v]}{W(a+3bu^2)}.
\]
用有理区间加减乘除和平方逐项包围；丢失关联只会拓宽。local softmax-weight logit导数为w_i B_i；它不是五动作floor-mixture的actor logit导数。归一化simplex cotangent可取WB_i，适用于sum delta p=0。

从mean虚拟根反向独立传播所有节点adjoint、terminal与edge-weight/logit区间，与原core.evaluate及bridge.evaluate_outputs逐项比较。每个binary64数转精确Fraction，要求到区间两端的最大距离不超过预冻epsilon*(1+max|端点|)，epsilon=2^-40；这认证本固定样本的数值误差，不是全参数域roundoff定理。输出端点可向外舍入到Q80网格以限制文件大小，比较使用该更宽的已证区间。

保存模型的raw leaf-mass梯度同时包含两个通道：
\[
 \partial_{\mu_\ell}J
 =(\text{group raw-edge adjoint})_\ell
  +(\text{root group-mass adjoint})_G .
\]
STOP仅根raw-edge项。前者已含node adjoint，不再乘一次；不能只回传组内条件分布而漏掉root到达质量。

## 共享actor链与formal logits

只对continuous_q声明actor坐标导数。原73叶公式给所有72物理node的q sensitivity；把同public actor的occurrences先求和，得到64个共享actor的五维s。用保存的五个正F32 raw字r，R=sum r、p=r/R：
\[
 \partial_{r_k}J=\frac{11}{16R}(s_k-p^Ts),\qquad
 \partial_{\zeta_k}J=\frac{11}{16}p_k(s_k-p^Ts).
\]
后式是formal p=softmax(zeta)坐标。实际F32 softmax(1.5*tanh(linear))还涉及归一、tanh及全部参数Jacobian，未在这个data-only任务中证明。不得把它称为硬F32/Hamilton/fine logits的真导数。

独立区间链和原core输出经物理质量映射得到的数值链逐分量比较；局部归一gauge及actor五logit的零和另核。legacy/fine只核固定law的NDU值和局部raw-weight数学算子，不虚构整数配额对logits的导数。

方向交叉核固定全部64共享actor×5坐标×3profile=960方向。每方向仅改变同一actor所有物理occurrence的raw r_k→r_k(1±h)，h=2^-16，随后正规化并应用原continuous floor mixture。它在0处的tangent等于formal logit方向，但不是有限exp位移。每符号仅重算对应context固定图，差分除2h再除8一次；base全局adjoint已含1/8不能再除。两侧合计1920context求值，FD一致容差2^-26*(1+|基准梯度上界|)。这是额外有限一致性测试，不声称中央差分给出全域误差证明，也不触发新theta、codec或策略选择。

## 计数与边界

9次core全图+9次bridge全图，585次逐local调用，1920次context FD；成功菜单共有17115个local调用，其中implicit正常调用5696个，保守runtime cap仍5705；9个额外虚拟mean根不计implicit。每次implicit最多96次原binary64二分。exact Q80逆根搜索为0。全部source字节在import前和结束后核；仅由ROOT在新任务执行。

固定13个private输入合计2941946B（含53718B verifier与4550B INPUT），每文件<4MiB，stdlib+两份原模块，无torch/numpy/scipy。拟工作30CPU/42wall、出版35CPU/50wall、512MiBAS、每输出4MiB/合计8MiB，原云60wall/45CPU上限内尚有包络；是否真实载体合法仍ROOT核定。完整14输出含9case、FD、ADMISSION、RESULT、RUNTIME、MANIFEST；失败保留已完成前缀，不填未完成case。源码和实际数据身份已静态绑定；正常终态未发生时不报通过。调用计数器仅包住原core.local_value入口转发原函数，未改原模块文件字节。mul计数器覆盖有理区间乘法与证书主要乘积，并非Python全部Fraction标量算术的完整追踪；其它固定标量运算同样受完整菜单、8192-bit及时间上限约束。

这项验证通过后，仍缺真实tensor terminal/rawweights与anchored feedback/canonical alias的联合构图、同theta Torch contraction及共同thetaF上的目标臂。17质量缺口不是本梯度测试的验收指标；本测试也不能关闭它们。

## 固定入口与失败保存

薄入口仅核原source/INPUT完整字节，按官方HEPTA_PRIVATE_INPUT_ROOT和HEPTA_PRIVATE_INPUT_ATTESTATION定位inputs/work，执行一次原argv。源码工作30CPU/42wall，含归档出版总进程35CPU/50wall；CPU起点取进程0，entry单调时钟传入source，SIGALRM只设剩余总deadline，RLIMIT_CPU软36硬37仍低于载体45/46。AS512MiB。无子进程、网络、Torch、NumPy或SciPy。hard kill或总出版预算耗尽可使载体不完整，按原外部失败保留，不能称正常通过。

当前private载体要求每个声明artifact存在。固定只声明DAG_REPORTS.tar.gz与DAG_CARRIER.json。归档只装实际存在的原JSON，不填缺失case、不重写原manifest。源正常必须14件全齐；源非零仍保持原非零退出。归档拒绝symlink、外部namespace和额外文件；原JSON单件4MiB、合计8MiB，完整gzip载体4MiB。超帽直接记transport failure，禁止删除结果凑限。carrier分别记录source_exit、source publication完整性、archive完整性与错误。官方两attestation由协议自动提供，不重复声明。

## 原有功能结果与剩余链

原合成24参数三种seed功能测试不在本菜单重跑；其源、6通过/2Torch跳过的原RESULT与本次两个原模块针交叉核对。当前真实公共分组是8个互异root、各7个child类，没有跨root child alias；本次不制造新的共享图玩具来增加覆盖。共享actor的物理occurrence由真实18-leaf text class等成员表导出，不能因两处F32概率字恰巧相同就合并public identity。

当前目标映射只到fixed phi和formal概率坐标。terminal cotangent不包含joint-quality的min在ties上的选择，真实F32 head/codec的量化导数、public-partition跨格、tanh/线性层Jacobian与827123参数VJP均留待后继共同thetaF训练接口。独立区间比较给每个固定数据分量误差界；960个FD另作有限数值交叉核，不将FD容差写成统一差分误差定理。

磁盘口径：8MiB仅指被载体受理的原科学报告目录；完整驻留的原报告8MiB＋归档4MiB＋carrier64KiB合计12648448B。系统receipt、private inputs与entry另列，不把整个磁盘称为8MiB。异常中断留下的额外/未封口文件须由carrier全部检查；超出受理帽会明确失败，不漏收文件来宣称完整。
