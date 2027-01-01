# EM 原分片 Q20 统计合并 → Q16 box-M：实际数值资格 001

## 结论和固定身份

固定新 HIA 库通过一次 x230 有限资格：44次VM、44次原生数值、8次原生ABI；独立Fraction参考一次，完成44例/1584原始整数和5关系。701项数值/ABI/关系检查及另6项合成元数据控制全部通过，各失败列表为空。job1a2d03f441e-17916-b62 authoritative succeeded/exit0/output_complete，stderr为空。

全部300份程序原件按原RESULT账本分19个只读批次取回，合计1,041,172字节；逐件长度/SHA256相符。PRIMARY_SEAL的244份主执行意图/返回哈希逐件一致。外部终态和实际断言通过分别保留。

固定编译器commit4959d90065628ef211531e7272e74d4f980d11b3，真实root tree fdff72db1a19bb025a975bceb5e6e7366ddf7549，335源/5,080,659字节。资格源包74a5a1c4d74cb2bf91ad0ada3dbd858bb250042a，计划SHA e3a5ca5c2697a6d9b6be42f0b8411290b56e10d495b7dc48b6ce650a3dd0e9c6，根审39497a72d102c0c066afaa6177ed50a9adcb12a5。新库58,832字节/SHA0495ab45bad7a1cf129eaa881b2cc075ab9754921525c8633fa26f528a22f255，真实build为a98、原28件包e718df08896398c74d302717236d270c89222179。未借旧HMM或联合读出资格。

原44/8/5输入d86ab5d9c7df7c3394355df42aee99669b42d1eb和参考2318b632c318c465a1b958cb1cd169b8a1a3dc23保持字节。准备job1a2d03e6464-17916-b54创建27源、核335编译文件与runtime、新库，8项AST通过；随后只有原science key hepta-em-shard-merge-x230-qualification001-once001-ed6d一次。

## 实际数值与拒绝

44数值有19个status0算术提案、2个空数据status1、23个明确拒绝。拒绝分布10×1、11×3、12×4、13×3、14×1、15×2、16×7、21×1、27×1。非0输出分配全部不写，输入/外围canary保持。八ABI负控使用实际576字节活分配，包括288/80长度、null、alias和513超过extent512。

N04集中与N05分片的参数/统计相同：[h,p,Fq,Cq,T,O]=[16384,49152,524288,3145728,2,4]；原kT/kO分别1/1、2/2。N05/N06重排十输出完全相同，N07八原贡献保留kT=kO=8。N03 T=0保留旧h=6882，同时p=49152。N14正半格h=8193，低一个Q20统计单位的N16 h=8192。最大合法O=1048576通过并按固定box投影；INT64_MIN/MAX、非法计数、T=O>0和容量溢出按冻结优先次序拒绝。

N37只用已保存的三个短episode字面后验核量化，没有重做posterior。分片量化Fq367213，集中重新量化N38为367214；本例Q16提案均[7650,50545]，原k分别[3,3]和[1,1]。故没有把重划分/重新量化冒充位相同。N37的F/C有符号误差−213/258998272、−69/258998272，上界各3/2097152；N38误差17/129499136、−69/258998272，上界各1/2097152。这些只包括原一次量化误差。

## 顺序、费用和资源读窗

各VM返回先持久，再写native意图；44VM及52native全部封存后才加载参考。完整oracle返回先保存，44逐例参考封存后才比较；host元数据最后执行，没有额外native。

VM总18,918步，最大639步，小于每例4096界。最终回执前墙钟5.183302030秒，self CPU4.945578049秒；user4.845363/system0.100214秒，最大RSS35,408KiB。参考返回前墙钟5,436,993ns、CPU5,000,031ns。52次native细窗口墙钟合计1,179,220ns、最大44,850ns；这些细窗口process_time_ns差全部记录0，不能解释为零CPU成本，也不构成稳定加速或网络收益。

cgroup前后MemoryMax536870912、cpu.max100000/100000。末资源窗口memory.peak40,308,736字节；前后memory.events的max/oom/oom_kill均0，nr_throttled也0。仅声明实际读窗，不声称其覆盖随后RESULT/stdio和外部回收。所需信号入口和末尾均未屏蔽，CORE0/dumpable0/AS512MiB/CPU20/25/alarm30秒实读保持。外层45秒未超时；后置system/user服务均not-found/inactive/dead/MainPID0。

## 收集故障与限制

科学作业成功后，独立只读打包key hepta-em-shard-merge-qualification001-recovery001-ed6d在H控制面超时，未获job ID，仍UNKNOWN且未重派。原请求/错误Git81395f48b9ed6cdd6155fe7e663ffdf2cb0b9dac保留。inventory查询因全量源读取时间预算拒绝，目录搜索因10000项上界拒绝，未绕开。300原件随后由19次有界只读文件批次取回，不是科学重跑，不修改原run或UNKNOWN证据。早期关键13件22c972108c99a721df5c81224123dc9ea6b6fc1d保留其当时部分恢复状态。

这项能力是有界整数充分统计量合并和实际box-M参数提案，不是“零参数估计”。没有原actor/BP/模型body/新随机观察。没有验证E-step浮点误差、陈旧KL、likelihood接纳、当前parent CAS或真实采用。六host控制仅合成结构，不授予真实owner权威。该有限资格不是全面编译器refinement、通用BP替代、训练质量或PoUW资格。
