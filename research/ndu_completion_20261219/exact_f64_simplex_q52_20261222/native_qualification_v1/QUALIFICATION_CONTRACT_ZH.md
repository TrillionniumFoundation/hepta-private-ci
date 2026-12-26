# Exact F64 → simplex → Q52：原生固定资格合同

## 本次交付

本包只准备一次独立 Rust 构建和一次固定 harness。原 Rust 核、原 26 病例、已保存的 JS 候选/独立参考结果、原 97 路径 compiler profile 和原 Owner7 均按完整原字绑定。本作者没有编译、启动 H、运行 Python/Rust/JS 投影、调用模型或改普通 ref。

原科学包正常提交为 bfb4f4d0856112cc6f43d03a0e3edc9db559bebd。旧 26/275 结果只作为保存的比较资料；本包不重跑这 26 个 JS 调用，也不重跑旧有限 NDU 的 19 次执行。

## 恰好 24 次原生调用

C01–C23 和 C26 的四个十六进制 u64 原词进入原生核一次。每词按其原始数值的八个 little-endian 字节保存，由 Rust 的 u64::from_le_bytes 还原；既不经 F64，也不经 JS Number 重编码。原正负零和 subnormal 身份保留。

C24_shape 与 C25_word_format 在外层验证原 wire 错误，原生调用均为零。没有加入第 27 个输入、额外预算测试或性质搜索。固定预期为 19 个完成和 5 个指定拒绝。原 C11 的 rho 为 4、active_mask 为 15，即使 Hamilton 输出恰好是一个顶点也不能改写 active-set 预期。

harness 写一个 start、24 对 attempt/return 和一个 terminal，共 50 行。每行写入后 flush。出现意外 verdict、panic 或输出失败即停止，保留此前原始行；未返回的 core prefix 保持未知，不能补造。只有正常收齐 24 个返回才进入完整比较。

外层逐项比较原 counts/rho/active set、排序/active 测试、floors/remainder 顺序，以及 decoded/numerators/remainders 的全部 18 个 little-endian two's-complement limbs。参考是原保存结果，不是本次新算的 oracle。

## 逻辑工作计数

Rust 的预算单位是 limb_visits，上限 8192。它与 JS 的 steps 不等同。正常四坐标完成路径由源码逐操作推得：

- additions = 38 + 5 rho；
- shifts = 20，decode_returns = small_divisions = 4；
- negations 在 16..28，comparisons 在 35..41；
- limb_visits ≤ 58×18 + 28×18 + 41×18 + 4×18 + 24 + 8 = 2390；
- Hamilton 增量等于 Q 减四个 floor 之和，范围为 0..3。

以上是该源码正常路径的静态计数边界，不是物理运算价格。harness 的格式化、分配、日志和外层比较也占实际资源。

C26 使用 Rust limb_limit=0。它应在 Decode 返回 WorkBudget，limb_visits=0、decode_returns=0，四个 decoded 槽均 None，原四词保留。但 from_shifted 在首次 visit 前已增加 shifts，所以 shifts=1。Rust 没有 decode_attempts 字段；不得套用旧 JS 的“全部工作为零”断言。

两项非有限和两项超域输入在 Admission 拒绝，所有实际计数为零（limb_limit 仍为 8192）。没有新增 BudgetProfile 病例。

## 原执行体系

复用 Owner7 f63107c6786ada223029e7ea0a572b5ed796f783，及其实际资格 5dcdc3a2695f03572fd4bc51749ad7dd140c5674 的 15 个关键运行文件。Owner 源原字不变，仍要求直接子进程返回、wait/ECHILD、原进程组消失、双 EOF、原 subreaper 恢复和完整持久 receipt。原 command helper 仅把可派命令上限从 11 收紧到 2。

唯一两个命令是：
1. 原指定 rustc 对原核和无第三方依赖 harness 执行一次 --emit=link；
2. 运行该实际编译并独立保全的 ELF 一次。

没有 Cargo 命令，不读 Cargo registry/cache，不引入其他模型或通用 scheduler。原 helper 文件中未调用的旧方法不构成本次工作范围。

编译器 profile 原件 64682 B / 76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4 不经过 JS 数字序列化。部署复制原文本，Python 按任意精度整数解析；实际完整 97 路径、97 个对象、5 个 manifest 和 7 个 fixed 对象在前后两次比较。原 profile 不等于当前环境已经通过，漂移或缺失必须拒绝。

## 保存与失败语义

新根为 /home/qian-qi/.cache/ndu-exact-f64-simplex-q52-native-282018167c22-v1；source_v1 与 AUTH 由 Root 在审核后 create-only 物化。run_v1 在入口前必须不存在。八个 Python 文件在物化写前和启动导入前分别只 compile，不 exec。

编译产物首次完整读取时另存为 execution_artifacts/q52_harness，独立 inode、nlink=1、0755，完整 SHA/readback、文件和父目录 fsync。原编译路径及其元数据保留，并与副本一起在最终再读。它们的实际 SHA 此刻均未知；不借旧 ELF pin。

两个 Owner 的 argv、空 stdin、全部 stdout/stderr、receipt 都保留。失败不删文件、不扩大候选、不换 key 自动重跑。入口尝试保留 first_error、cleanup errors、源/运行文件/编译器/ELF 的首末身份及部分输出。单个失败的原始 stdout 是真实前缀；不能用期望值补成完整结果。

正常有 16 个输出文件，其中 MANIFEST 的 15 个成员包括两份 ELF、十份 Owner 原件、ADAPTER/COMPARISON/RESULT；MANIFEST 不递归列自身。晚期写入/close/fsync/readback/时限失败可能发生在 RESULT 已经写出之后，因此接受须同时核原 H0 全终态双 EOF、最终 terminal、整个 MANIFEST 和全部原件。早期 RESULT.passed 单独不充分。FINALIZATION_FAILED 是尽力保存；H 非零和原日志仍是失败证据，不能要求失败过程一定写完所有说明。

首批 CORE_INDEX 7732479ee6bb4517be7167054954258578f9435e 保留。之后仅 FINALIZATION_DELTA 的 2 hunks +3/−1：OUT 创建后同步 ROOT 目录，并在最后 terminal 保存晚期 byte-reader cleanup。最终 entry 为 7c0d0f2a982134c3d3b4dd677c88c6a6b71466f4；其余核无变化。

## 有限资源与实际边界

提议 H300 秒、work240 秒、final285 秒、1 GiB/CPU100；rustc120 秒、harness30 秒。它们不是已观测足够。工作时钟从 entry 开始，bootstrap 仍受 H 的总时限；没有通过证明就不扩大。

17 payload 为 372185 B，连 SOURCE_FREEZE 共 18 文件/374708 B；AUTH 最多 65536 B。显式 Reader 的返回字节加 Owner stdout 预留不超过 4 GiB、调用不超过 32768，每次请求不超过 1 MiB。因此任意短读的请求字节另有 32 GiB 上界，不能把返回字节帽当作请求帽。按原固定对象加保守输出帽，完整读取合计上界 1704764328 B；bootstrap 的 16 MiB 请求帽另计。

原 Writer 为 64 MiB，Owner 直接流另有 3 MiB 上界。两份接受 ELF 各不超过 16 MiB，接受输出总上界 42205184 B；若另有失败 marker，则 42270720 B。编译临时文件受时间/内存及新根 256 MiB 的采样门约束；这是采样，不是每个瞬时写入都被拦截的文件系统配额。最低可用空间 512 MiB 也必须现场检查。

完整读取、hash、编译器隐式文件读取、Python import、目录扫描、格式化和实际 wall/memory 不等于上述 limb 逻辑计数。没有把任何未知物理费用填成零。

## 接受范围

成功只表明本次明确环境和这 24 个原生固定输入与保存的精确结果一致，另两项 wire 拒绝符合合同。它不构成全部 binary64 输入的枚举证明、性能结论、Rust/HIA ABI 资格或生产部署成功。数学普适性仍须依原证明的前件评估。

Root 审核、普通源发布、create-only 物化及批准 AUTH 后，才把 REQUEST.template 的 AUTH SHA 槽填成实际值，并固定原请求一次派发。当前所有编译、ELF、H、内存、耗时和资格结果槽均为 null。
