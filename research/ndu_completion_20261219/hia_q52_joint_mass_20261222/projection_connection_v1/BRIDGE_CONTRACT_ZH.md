# Saved Rust Receipt → Q52 adapter → actual HIA ELF

## 固定范围

本包是一个新的连接资格，尚未编译或运行。原 Rust24 的 24 个完整返回记录作为固定输入；原 projection 的所有 input_words、complete、first_error、phase、work、prefix、output 字段都保留。只调用原 safe adapter 24 次，其中 19 个原 Complete 记录各进入一次真实 HIA ABI，5 个原失败记录在 adapter 的 ProjectionNotComplete 门拒绝且零 FFI。原 C24/C25 是 wire-only，未制造 typed Receipt，也不重放。没有新增对抗例、投影、VM、JS、训练、模型或 Cargo 调用。

原 Rust24 actual：fbb9dacfbea6be2fd4c5f16727da9874cc98457a。原 HIA actual：1aa484805fa95b276aa2a3a3322f6c3b5644676f。原 adapter 19d3219fdf583ec64495097f83b006218f129d57 和 projection 类型源 7731c5f071d09e0790e736f38504d6e1ee09573b 完整原字复用。包含 projection 函数定义不代表调用它；新 harness 没有 project_q52 调用。

## 输入身份与数值表示

原 stdout 102607 B / c96f115863c12c724ba0d1e51ecb657835c3e48a6841a4e89b941220763cc32b 与原 RESULT、MANIFEST、Owner、H、Root review 完整接合。saved_receipts.rs 是此数据的逐字段 Rust 常量表达；实际入口在 rustc 前用独立 Python renderer 重建完整源码并逐字比较。所有原 u64 word 使用 16 位 hex 数值字，不经 F64 或 JavaScript Number 重编码；18-limb 数组的顺序不变。原 nanosecond 元数据只保留原文并由 Python 整数读取，不能 JSON Number 重新保存。

FFI 是 Linux x86_64 little-endian SysV AMD64 的
`(u64,u64,u64,u64) -> u64`，
符号 `q52_four_mass_admit_v1`。四个参数的顺序固定为 q00,q10,q01,q11，Q=2^52。这里只验证整数质量的非负范围和精确总和；fixture 的坐标语义并不自动成为真实校准概率。该类型没有向 portfolio 权重 w 或 preference 参数 P 的隐式转换。

## 实际 ELF 与证明的边界

部署的共享对象完整保持 13728 B / 2da032e886cf3b5a34dc0629cfd7bcbc2805a4278084bddab633fae59e038c7d，不由本包重建。原 BUILD、NATIVE_VERIFICATION、EVALUATION、MEASUREMENTS、NATIVE_OUTPUT_BINDING 五件完整保存。普通 Git JSON 有且保留一个最终 LF；其 whole-file SHA 与原 HIA artifact SHA 分开，入口以 raw[:-1] 接合原 artifact descriptor，不改写原件。

原 BUILD 的 emitted machine-text SHA 与最终经链接 .text 的 SHA 含义不同。本包只固定完整最终 ELF；不会把两种 text SHA 的不同误报为文件变更。原最终 ELF 的 .text 858 B、frame 288、唯一公开函数和 unresolved abort 均按原报告绑定。

原 encoding_check 是同实现完整重生成，不单独构成独立语义证明。lowering_refinement 是独立 SafeCore 的 all-input 条件结论，仍依赖明列的 SysV caller、至少 16 KiB 活栈、实际加载/abort 绑定、模型/solver 等前件。global_safety_proved 和 execution_authority_granted 都为 false。原 EVALUATION 为 unchanged，adopted=false，net_optimization_benefit_proved=false。本包不改这些字段，不声称速度或收益。其它 proof/cost 依赖全件保全仍由 Root 单独收尾，本桥不宣称全 artifact 闭合。

## 新主机加载接线

先把原 ELF create-only 保存到新 run_v1/build_inputs/libq52_four_mass.so，fsync、完整读回、核独立 inode/nlink1。rustc 用 include_bytes! 嵌入该文件，仅作 loader 的完整字节比较；运行时 dlopen 的也是此同一路径对应的 held FD。它不是 mock callback，也不是把 ELF 编成另一实现。

loader 在赋予可调用函数前完成：固定 executable、无 LD_PRELOAD/LD_LIBRARY_PATH、canonical 单链接文件、第一/第二完整字节 checkpoint、dlopen RTLD_NOW|RTLD_LOCAL、唯一 dlsym、实际 symbol 落在该 ELF 的 executable mapping、加载后其它文件映射不变。最后第三完整 checkpoint 和 maps 对比后显式 close；不调用 dlclose，已加载 handle 保留到进程结束。

允许的文件映射仅为 retained harness、这一个 ELF 及已固定 compiler/Owner runtime 中的 libc、libm、libgcc_s 和动态 loader。三次 maps 的完整文件行都保存。新主机出现额外/不同映射、版本漂移、非 canonical 路径、短读耗帽或 ABI 加载失败均真实失败，不继承原 HIA 主机的数值/加载资格。此有限观察不消除并发、恶意 interposition、signals 或硬件故障等原证明外前件。

## 调用与失败前缀

原 adapter 保持 forbid(unsafe_code)，只新外层 loader 含明确 FFI unsafe。每个案例先 flush adapter intent（完整原 Receipt），每个实际 FFI 先 flush native intent，再进入已绑定函数，返回后 flush native return，最后保存完整 adapter receipt 与原 projection_after。正常共 89 行。Owner 独立保留原始 stdout/stderr/argv/stdin/receipt。

abort、kill、timeout、pipe 错误可能只保留已发生的前缀；缺 return 不能当作原生拒绝成功。callback Err 不能被解释成“未发生 native 工作”。晚期 close、身份、清单或 terminal 失败不能由先前的 passed 字段覆盖。只有新原 H0、完整 durable terminal/双 EOF、两个原 Owner 成功门、全部输出原字接合共同成立才接受。

成功正常输出 17 文件，MANIFEST 的 16 members 不含其自身；发生最终保存错误可另有 FINALIZATION_FAILED。旧失败文件与原调用记录不修改。所有实际运行字段仍 null。

## 有限覆盖及资源

这 24 个固定输入只覆盖原 19 完成连接和 5 incomplete 前缀拒绝。ReceiptReuse、MissingOutput、伪造 complete mass、callback panic、非法 native status、trap 等源码分支没有被本包新测，不能由全读源码称已测。

两次原 Owner：一次 rustc，随后一次 harness。H300 秒/1 GiB/CPU100，工作240秒，收尾285秒；rustc120秒、harness30秒。source 含 freeze 31 件/936872 B。显式读上界 1708029473 B 小于4 GiB，原 writer64 MiB/disk256 MiB/至少512 MiB空闲门不变。新 harness 双流各1 MiB；sourcehost ELF 与 retained harness 的完整副本另有真实读写账。maps、loader、adapter 的逻辑次数单列，不当成物理 I/O 或 wall-time 证明。上限是待执行合同，非已证明运行足够。
