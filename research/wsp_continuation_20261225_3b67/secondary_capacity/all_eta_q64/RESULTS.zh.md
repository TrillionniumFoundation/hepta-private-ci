# Secondary 全 η 容量：四个受约束分支仍待闭合

## 结果

唯一冻结运行给出原 secondary 单 law、原三预算、相对 own root SUBMIT_0 的最大 NDU 增益区间：

0 ≤ capacity ≤ 240057320896417942 / 2^64。

上界的向外十进制区间为 [0.013013533441847310, 0.013013533441847311]。它严格为正：本轮没有证明容量为零，也没有得到正增益可行策略。

完整来源有276个不同的正概率终端 loss 原子，84个高于原 CVaR cap；剩余192个η完整计算。187个根上界严格负，η=1/ordinal184精确0，仅下列4个为正。

| ordinal | η 的向外十进制区间 | 根上界整数 / 2^64 | 根上界的向外十进制区间 |
|---:|---|---|---|
|188|[1.037500000000000005,1.037500000000000006]|94426199188800481 / 2^64|[0.005118854515002322,0.005118854515002323]|
|189|[1.042499999999999997,1.042499999999999998]|152678647871847388 / 2^64|[0.008276726085740313,0.008276726085740314]|
|190|[1.043750000000000004,1.043750000000000005]|167241760042609212 / 2^64|[0.009066193978424816,0.009066193978424817]|
|191|[1.050000000000000002,1.050000000000000003]|240057320896417942 / 2^64|[0.013013533441847310,0.013013533441847311]|

最大ordinal191的η等于来源原cap，不能换成21/20。全部192点和四个正点的精确有理记录保留；显示数字没有替代原有理数。

## 数学含义

原目标 J=mean−CVaR_0.95(loss)/4−inclusive_calls/100 不变。E6只供预算；增益参考始终是本law自己的root SUBMIT_0，J约0.02606782320140112。

有限支撑CVaR的最优hinge参数可取一个正概率loss原子。又有H_eta≥eta，所以原CVaR≤cap保证可以选eta≤cap。本次从完整已绑定secondary终端核重新构造覆盖，没有复用仅适用于primary的旧η筛选。

Bellman递推保留原调用成本，−eta/4−J_root只放在终端一次。mean/calls约束被放松；risk只用于η覆盖，没有逐策略施加H_eta≤cap。因此正值是放松问题上界，不是合法收益见证。未导出Bellman最大动作策略，也未传播其PMF。

η=1的旧LP q1上界约1.4241e−15。本轮更松的Bellman问题在η=1取得精确零界，补上该方向的精确结论；旧q1所有源、候选、上界和成本均原样保留。这不能关闭另外四个η>1分支。

## 计算和独立检查

每个动作先用Fraction算完整值再ceil到Q64，节点取所有合法动作最大值。η=1/action4的root基线在有理数层精确抵消，不强制整个根上界为0。

同次程序中的独立公式从fee/posterior直接写mean与hinge，核全部原terminal/continuation动作及所有node max。实际完成192个新Bellman passes、278976个生成动作ceil、278976条独立动作不等式、76032个节点整数和76032个node max相等检查。来源terminal kernel查询1188次、正概率atom记录1980个。每η完整396整数先写JSONL并fsync，再继续；原JSONL与24个8点gzip块均保存。Q64整数及新有理数Q64端点全部是字符串。

根代理另以独立源码对已保存数据完成一次资格：278976动作不等式、2838个有理编码、1980atoms/1188kernels、完整支撑及最大值均通过；0新Bellman/LP/PMF/model。该独立审计仍继承原world/E6预算来源绑定，并未重生成world。

独立审计位置：root_all_eta_record_audit_v1。VERIFY.py 12616B/SHA ff27236a15cee13616bdf9c7b796ebaf06ce52723cbcf347935e67fc0474bb73；RESULT 1102B/SHA 61e17427d36f365cfb265ed1f8a8185eaa3a00aef20eee8f2047b1bfa00ea372；可信job 1a2af916c13-d253-2a5ae succeeded0。

## 范围与成本

原396节点、437边、1453合法动作、两law分别792个terminal posterior及rho加权残差完整绑定。零加权残差没有被解释为两转移核相等。原q1七输入加q1 source/protocol/result共10输入，以及本轮3控制文件，before/after全一致。

history范围条件：T仍是完整canonical history条件下的受控核，终端K仍是该history/node/action条件下的核。经验聚合图本身不证明现实环境满足它。独立内部随机化可被覆盖；当前episode新增reward信息不在本证书内。纯law识别信号若给定law后与当前环境独立，只选择原单law策略；由于仍有四个正界，关于其容量的必要门尚未关闭。

科学job 1a2af88a497-d253-2a4cf，稳定request wsp25-3b67-secondary-capacity-all-eta-q64-q1，可信succeeded/exit0、output_complete和terminal_publication_confirmed为true，无超时/取消/重试。

SOURCE.run墙钟含最终序列化6.235551663907245秒，CPU5.725263351000001秒；RESULT写入前墙钟6.233019878854975、run CPU5.72483519、进程CPU5.756956069秒（后者另含启动/入口成本）；RSS36664KiB。实际RLIMIT_CPU45/50秒、AS1GiB、affinity[0]、nice19。H请求75秒/CPU100%/512MiB/nice19，不等于独立运行中cgroup enforcement核验。

新LP、完整策略PMF传播、world、模型、梯度、参数编辑、native均0。来源E6保存PMF解码一次，root原两个terminal原子直接指标一次；新数学计算明确计192个Bellman passes。

## 原件与交付

SOURCE.py 37035B/SHA55895c88ac52d7f07097cd7d82c79b4e0d22ecbf71b2782849d04d70dad2d271；
原PROTOCOL 7459B/SHA525939b9cf2053b1bd0e77f6bbe26b6cf05ea5304df188d83abc87c3a51e1f4f；
原RESULT 24550B/SHA30290ea49bbe3ab4c79565eb6e38a9cbef50373c8129a8537e1a2ec06191b23c；
ETA_SUMMARY 234425B/SHAd55d8030e7cd615858268ed118ef615b561aeb6b84875a8c125e763c2925f979。

READONLY_ROOT_BOUNDS仅从原保存结果提取正/负/零η及向外十进制，没有新Bellman/PMF/LP。私有包保留全图、全向量、十输入、原控制和H回执；公开包只给原源/证明与明确派生，不包含私有图/权重/机器路径。去路径公开协议不可执行，需要原私有协议和输入才能复现实机。

封存时JS工具runtime重置；原科学已终态并在ROG完整保存。随后只读核原目录及原projection之后58个remote request：没有collection-v1任务或输出，仅查询脚本自身含匹配字串。封存恢复属于元数据/文件交付，不重跑科学。所有已有原件保留。

下一步只准备四个剩余η的受约束上界资格，不将待证范围缩小解释为所有blocker闭合。
