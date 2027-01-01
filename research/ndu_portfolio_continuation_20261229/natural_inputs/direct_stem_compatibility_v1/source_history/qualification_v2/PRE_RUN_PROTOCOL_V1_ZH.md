# Direct-stem B01：固定六前向资格 V1

状态：SOURCE_ONLY。本文与入口源码在首次模型执行前冻结；目前只有源字节、AST 与名义接口复核。运行由 runtime 唯一调度，须另经 root 的最终 RUN/运输门。本阶段不运行原8项CPU资格、HIA数学轨迹、自然训练或质量评估。

## 1. 身份与范围

依赖 direct_stem_compatibility_source_v2 的12份精确源码，SOURCE_FREEZE_V2 SHA256为1dfa06752e2a48d7ab971bd8bbcdcbbf8c755cccc79656a54583ce214d7e1478。其program、consumer、source_profiles与V1修复候选逐字相同，只有native_renewal增加实际导入来源检查。原仓基点82655405824dbd8bd56d55fd86ae0d11ae35d849；legacy数值模型ae37与current数值模型3e9的差异不抹去。

本包的职责是当前V2的加载、参数映射、原有局部state格式、新进程续算和从真实参数导出回读。它不证明七类head已有自然语义、HIA可执行整个模型、训练改善、旧新浮点位级相同或local snapshot具有owner/fencing权威。

真实legacy manifest为可选、单独带SHA的输入；缺少时明确not_supplied，历史覆盖门为false，不生成改标签的“历史原件”。如只提供manifest，仅核布局/声明，payload_verified与execution_admitted均为false。已保留的V1源审和问题回执不覆盖。当前6前向可通过而历史执行兼容性仍未建立。

## 2. 固定模型与输入

只调用一次原build("smoke", chunk_mib=1)：2层、width64、input32、七类各dim4 MSE probe head。独立形状表要求37,212个F32参数、32个参数Tensor、16个Linear、0 buffer。赋值程序、原tensor layout与全部source pins保持不变；参数没有训练或随机采样。

输入为C-order [2,5,32]，元素i使用((i mod17)-8)/8，i=0..319；初态第l层、第c个b/ready分量、第b个batch、第j个coordinate使用((j+3l+5b+7c) mod17)/16。所有值精确可表示为F32。输入公式只在父进程执行一次；fresh子进程不接收prefix文件或生成公式调用。

原load_direct_stem完整执行meta构造→CPU to_empty→逐Tensor全赋值。每次加载都保存真实参数副本，独立枚举32个名称/shape/F32 bytes，与CheckpointReader的完整工件逐参数比较；检查37,212标量、0 buffer、CPU、requires_grad=false、grad=None。完整工件核验与manifest-only检查分开记录，元数据不是过去执行的真实性证明。

## 3. 固定工作表

| 次序 | 进程 | root forward | batch×steps | dense MAC | cell coordinate updates |
|---|---|---|---:|---:|---:|
| 1 | parent | full sequential | 2×5 | 366,080 | 1,280 |
| 2 | parent | full parallel | 2×5 | 366,080 | 1,280 |
| 3 | parent | prefix sequential | 2×2 | 146,432 | 512 |
| 4 | fresh child | restored suffix sequential | 2×3 | 219,648 | 768 |
| 5 | parent | cold original sequential | 2×5 | 366,080 | 1,280 |
| 6 | parent | cold exported sequential | 2×5 | 366,080 | 1,280 |

每个root实际经过16个Linear；每batch-token的dense MAC为64×32+2×4×64×64+7×4×64=36,608。共50 batch-token、6 root entry/complete、96 Linear entry、1,830,400 dense MAC、6,400 cell coordinate updates。所有数值来自实际pre-hook独立累计并与固定公式核对；不能只填期望值。

每次输出保留hidden、7 heads、两层各b/ready final state。总逻辑Tensor bytes为50×(64+7×4)×4 + 6×(2 layers×2 components×2 batch×64×4)=30,688。它不含重复保存、NPZ/JSON header、临时Tensor、非线性操作、hash/IO/导入或实际CPU时间。模型加载4次、meta构造4次、CPU赋值148,848标量；分析构造1次；从实际参数导出1次。0 backward、0 optimizer、0 native数值调用。原生Python admission helper额外2次（1正向准入、1跨根拒绝），不会执行原HIA数学资格。

所有root/Linear/block hook rows、完整raw outputs和各模型参数均保留。阶段异常允许少于6次且最终失败；不会为凑计数重跑或用新输入替换。

## 4. State 与真实参数导出

prefix后保存原session_state_v1的两个[2,2,64] F32数组，绑定当前manifest SHA、consumer SHA、真实Python/NumPy/Torch/线程/scan数值配置，cursor=2。写入沿原严格[0,1]检查，不预先clamp。fresh OS PID只收到checkpoint路径、snapshot、后3步输入和绑定；读回b/ready payload SHA必须等于父进程真实prefix终态，续算1次。

子进程只调用suffix的显式input reader，记录真实读取次数与身份；这不是OS文件系统权限隔离，不能宣称绝对无法访问父目录。子进程没有运行prefix或input generator的代码路径。父观察实际PID与exit status，并逐字核子进程保存的output artifact。

导出fill直接读取已加载模型的实际CPU参数，不重算DCT。导出目录必须全新，所有32个Tensor payload SHA与原工件相等；原construction metadata仅继承完全相同参数的声明，另留predecessor manifest和实际导出事件。再load_direct_stem→全局第6次root回读，不重标签旧ae37权重。旧session格式只是research-local continuation；本阶段没有owner、antirollback或外部delivery claim。

## 5. 固定数值和不可变门

参数映射、导出payload、snapshot读回和同环境同算法的两个cold reload输出/终态要求逐字相等。sequential/parallel、prefix+fresh suffix对全hidden/head/state沿原阈值atol=2e−4、rtol=2e−5逐项核验，保留每项最大绝对差。

每个output数值需finite。state容差域为[-3e−6,1+3e−6]，但snapshot仍采用严格[0,1]原门。hidden以实际已赋值权重的逐行L1界核查，界≤8，实际|hidden|≤界+2e−4；这是原实数矩阵界和诊断裕量，不是全舍入形式证明。完整原模型参数、原输入、初态、父/子CPU RNG都要保持不变；不以容差接受权重变化。

## 6. 固定拒绝与 actual import gate

24项主拒绝：
1–12为未知schema、错误profile、profile定义SHA、compiler、upstream、额外metadata、typed contract、config、construction、Tensor name/shape/dtype；
13–16为输入dtype、输入越界、state shape、state越界；
17–19为独立副本config源错、model源错、未知profile；
20–23为snapshot consumer、manifest、generation、cursor不符；
24为完整工件中真实payload byte损坏。

每案先保留变异对象，再记录实际parameter/meter/RNG的前后深观察，要求ValueError且全部不变；不得进入模型root。source副本只改变一个字节，不能被当作历史模型；pure source_profiles副本装载2次（标准库函数检查，不导入Torch模型）。

另1项R1实际跨根拒绝：在模型已由正常当前包加载后，将相同current config/model字节复制到新alternate_root，调用新版admit_upstream_import指向新根。文件pin应匹配，但已缓存父包属于原根，必须以明确cached-parent错误拒绝，sys.path与原cached module对象不变。正向准入检查实际model/file/spec与两函数CodeType内容；不清sys.modules、不改包路径、不monkeypatch函数。用临时Python profiler观察helper两次进入以及NativeRenewal构造/step零进入，finally恢复profiler；这不是重跑原HIA数学或验证其native binary。共25项拒绝，6模型forward不变。

load_direct_stem没有替代source_root参数；正常relative package import的program/source_profiles/config/model来自同一父包。在新进程、冻结单包、源前后核、实际module路径核条件下，它不会出现HIA“核根A、固定名却执行缓存根B”的正常跨根用法。热替换文件/__path__、任意同进程代码篡改不在本资格保证内。

## 7. 执行、失败与资源

未来命令（绝对路径由RUN绑定）：

python -B <repo>/tools/hcsn/direct_stem_20261227/compatibility_qualification_v1/qualify.py --mode full --repo <repo> --output <new output> --source-freeze <freeze> --freeze-sha <exact SHA>

entry先逐项核所有source，再导入候选；结束或普通异常后再次核源。Python3.12.3/Torch2.9.1+cpu/F32固定，1 affinity CPU、Torch1/interop1、AS16GiB逐进程继承。内部120s，全科学树180s，外H300s；child等待不超过60s且受parent剩余时间约束。H MemoryMax请求2GiB必须由独立运输明确请求，是否aggregate enforced仅以实际资源回执为准。入口不把AS或请求值写成整树硬限制已证。

Evidence逐阶段fsync；模型返回后先存原输出再判门；参数加载后先存实际参数再核逐Tensor；unexpected error保原异常与live阶段/计数，最终QUALIFICATION和stdout/stderr尽力保存，保存失败不能把科学失败改成成功。源码中的原write_checkpoint自身会清理其未完成私有临时目录，本资格不声称可恢复该库尚未发布的中间chunks；已发布文件、所有可见资格残件和原error均保留。硬kill后只有已fsync记录可保证，不伪造最终计数。

运输必须在整树静止/ECHILD之后才hash/归档。本模块父仅直接wait一个child，完整整树清理和外层资源由已审运输监督器负责，不声称入口自身拥有subreaper。全部checkpoint/state/output/parameter NPZ留private；公开固定schema JSON、EVENTS、logs、源与身份。成功/失败都不得删不利结果或为了“通过”改输入、阈值、次数。
