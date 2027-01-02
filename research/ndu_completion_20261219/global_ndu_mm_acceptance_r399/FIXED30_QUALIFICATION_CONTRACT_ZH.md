# 固定 30 项系数嵌入资格

**SOURCE_ONLY：候选、参考菜单、原生 HIA、模型与优化器均未执行。**

候选 fixed_hia_mm_embedding.py 原件为 Git 19d731733f8a7e5327afbd21051ee301a81a0b41，11,888 B / 1710b948f336fe4129c775aeac41f18a8dd81c8ae42d1764658d4c3b61458c1e。四个依赖逐字复用原父包。数学独审原包 a9e2e1677b4d544300174bdfc3fafb9664f259e9 已由根审阅；本包只增加固定独立参考和运行保全层。

## 独立参考

每次完整输入包含人工构造的原 atom、整数 count、完整费用、policy/version、各自 execution 声明、共同合同及两侧误差。它们不是真实总体覆盖或账本证据。

参考在每个原 atom 上独立计算并加权：
- 原 surrogate 点值 f(y)=y-beta*(y-eta)^2/(2*lambda)。
- c=1+beta*eta/lambda，k=16c/15，C=max(kL,kU)。
- 点坐标 M(y)=C-ky、Q(y)=4*beta*y^2/lambda。

参考不读取候选的约简 mean/second 来重建坐标，不调用候选坐标函数。15*(M_old-M_new)/16+(Q_old-Q_new)/8 必须与原点值差精确相等。C 允许为负；两坐标仍非负。它们不被称为一个新 payoff 的矩或新的 NDU。

原锚定误差、两侧误差、extra_debit、threshold 仍使用原目标单位。旧坐标向下、新坐标和扣除字向上舍入；K/(16S) 的损失严格小于35/(16S)。每个 u64 字及完整共同支持的 checked-add 总和必须分别合格。

原 J 另由直接中心方差计算；仅在整数平方根给出精确有理根时报告 J 精确值。old 等权(-2,0)、new(-3/4,-3/4)、beta1/4、delta1/3、eta-1、lambda2、root2 的 J 增益应恰为1/3，S480 的五字为(448,480,336,135,0)，下界79/256。

## 固定边界与拒绝

S80 的 old=-1/new=-3/4、beta1/4、delta=lambda1、eta-1、root1：
threshold31/128 时五字(64,80,48,45,310)，K0；
threshold 减/加1/1280，K应为+1/-1。

完整菜单包含零 beta、零/负/很小 c、负 C、净费用改变排序、未知费用/误差保留、同数值不同身份、非均匀权重、根65与lambda64的非接触、错误根、u64 单字与总和溢出、float/bool类型及256位拒绝。

晚拒绝使用 p=2^127+1、t=2^127+3，old0/new(-p/t)，beta=delta=lambda1、eta0、root1、S1。原 q=p²/t² 为255位，原 surrogate 差为256位。候选 M=16p/(15t) 已完成，随后 Q=4p²/t² 达257位，必须拒绝。核验要求 candidate role、mean/raw_second/linear_mean/M、最后成功操作和当前失败乘法全部保留，Q 不得伪造存在。前缀参考直接读两原 atom 计算，不放宽候选位宽门。

计划账：30次候选调用，20返回（18数值+2原始未知保持），10预期拒绝，27次原adapter进入；18完整参考+1前缀参考，原atom行44+2=46。上述是期望，不是实测结果。

## 单次运行与证据

RUN_ONCE 在新的独占0700目录保存完整freeze、11来源及复制读回。一个固定解释器子进程设置 PDEATHSIG/原父PID，执行已读且已核pin的源字节。每项原输入先落盘，返回/原异常/完整journal再落盘，随后才做参考或下一调用。保全失败锁存；不自动重试、不换key。

父/子分别设置 CPU、AS、FSIZE，父45秒阶段和5秒独立硬退出收尾，子35秒阶段。原子数和 Fraction 不被视为硬资源保证。原目录输入和私有freeze/source都核使用前后字节/元数据；读写close次错不覆盖首错，部分写入记实际前缀。

正常接受要求原child rc0、完整durable双EOF、最终stdout与OWNER_RESULT完整相等、固定计数、源后检查、无主次错、原子进程reap与group absence，以及父最终rc0/完整RUN_RECEIPT。早期passed字段不足。RESOURCE_CONTRACT.json给出全部界限。

磁盘失败时只承认实际保存的前缀；before/after只证明采样身份与字节，不证明消除了所有外部并发写入。SOURCE_ONLY历史 affine 草稿不进入本菜单。旧HIA run53254162237只是固定Core的既有参考，本次native_calls=0。

通过后的范围仍只是一组声明有限法则的算术与留证连接；不证明生产owner、真实覆盖、费用真实性、CURRENT CAS、训练/部署、全局最优或新原生执行。
