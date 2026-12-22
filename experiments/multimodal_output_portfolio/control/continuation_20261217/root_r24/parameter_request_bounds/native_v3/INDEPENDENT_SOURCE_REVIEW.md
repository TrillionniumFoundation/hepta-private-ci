# PARAMETER-REQUEST-BOUNDS v3：独立源码增量审阅

结论：最终 DEL **bce4645b7b29a1ec6625099010ae812db55c0ae2** 的本次增量源码门通过，未见阻止 ROOT 单次执行唯一 fresh-v3 REQUEST 的缺陷。该结论不包含 Python/Rust/Cargo/H 实际执行，也不保证新资源轮必然成功。

## 已完成的独立复验

本审阅全取17份当前输入及23份继承输入。实际执行 checker 64ce09242e4587d5ba03d2569e8a9dc863c3f584，重放385个既有门和144个新门，**529项及整个结果对象**与 671c36f9d615956f0923099679e824b2fb3305ef 完全一致。

另用独立统一 diff 解析器逐 hunk 核验全部前像和后像。三文件完整还原无差异：carrier 7 hunks，20增5删；helper 1 hunk，7增2删；wrapper 2 hunks，3增2删。完整 receipt **66c8a295a8540fe766b90b51f2644be753838997** 保存全部输入身份和独立补丁结果。

此前已审的真实63源闭包、两实际库、真正 ProposalWindowV2 导入、注册依赖版本、原产品修复与测试没有变化。新增审阅不扩张成新的全仓语义覆盖。

## 真实 v2 失败与证据边界

任务 1a29d98c7e8-d253-9faf 为明确终止 failed1，非超时。RESULT **54336f1f49e812454700c936a276599ed697778b**、MANIFEST de520816d977a5eec5bd16a299aa1c2a2defff37 完整保留。

完整15条实际 forwarding records 中，generic-array 宿主 build script 确实带有固定 cc 和 --threads=1；实际 Cargo compiler-artifact 与 build-script-executed 都存在。原 host 参数传递阻断已经在真实执行中越过。

随后 types 的 compiler-message 报 encoded metadata 创建时 ENOMEM。Cargo 返回101，build-finished为false；此前10个真实依赖 artifact，全部18个命令保持归档。旧1、旧2、after3和formatter均未开始，不能计作任何产品方法通过或指定旧反例。

我独立读取并核验官方 Rust 1.96 原源码身份：encoder 8bf919dab8e79d96cd2c8e9f48e42aab731979ce 的 EncodedMetadata::from_path 打开非空文件后调用 Mmap::map；正常非Miri/wasm分支的 memmap d64a5862f4e76bfbef597c3af08cce97ffbb2939 使用只读私有文件映射。这支持针对虚拟地址空间作一次受控调整；它不是已安装编译器的反汇编或对唯一失败原因的证明。

旧轮没有实际 AS pair、VmPeak、cgroup peak 或 RSS 观测。不能把 ENOMEM 唯一归因于原512MiB AS，也不能说已证明物理内存充足。外部 registry 源的构建后复查在 rc0 门之后；该旧轮没有执行到，不能把前置准入成功改写为后置复查成功。

## 本次实际变更

child_limits 仅把所申请的 RLIMIT_AS 从536870912改为1073741824。原 soft/hard 继承收紧逻辑逐字保留：任何更严现有限制仍取较小值。没有解除继承限制、改宿主权限或写 cgroup 控制文件。

H REQUEST 的 memory_max_bytes 仍为536870912；CPU 100%、nice15、H超时210秒以及工作180/发布200秒、子wall30秒、CPU60/61秒、FSIZE16MiB、NOFILE256、CORE0均保持。这里区分虚拟地址空间上限和 H 内存请求，未把 cgroup 记账额度误称为纯 RSS。

wrapper 只增加 resource 导入、trace schema v2 和 exec 前的实际 RLIMIT_AS pair。原完整 argv、host/target链接参数、私有0600有界append、fsync、os.execv均保持。记录在 exec 前，仍不代表编译成功。

helper 严格要求新的完整 trace 字段；AS pair 为两个真正整数，且满足 0<soft<=hard<=1073741824，允许更严继承值。缺字段、错误 schema、非整数或越界均拒绝。实际失败时完整 trace 仍先保存，再执行 Cargo rc0 门。

carrier 在每次完整 capture 后和结果发布时只读记录父进程与已回收子进程的 ru_maxrss，以及父 AS pair。Linux 的 ru_maxrss 单位为KiB，RUSAGE_CHILDREN给出已回收子进程中的最大值；它不是该次命令的独占峰值、并发进程树RSS总和、虚拟内存使用或cgroup峰值。新增字段已明确此范围，没有用观测值代替已有资源上限。

## 原资格门继续必需

真实离线依赖必须完整构建。原方法仍为旧1正例、旧2指定 Ok-vs-InvertedBounds panic、after3通过；每个指定方法执行1、filtered4、ignored0、measured0。outside旧方法在101/-101首个断言失败，不能另计后面的i64极值为旧原生失败。

真实 just fmt 必须退出0，所有测试源码格式后逐字不变；源码/工具/wrapper/trace/依赖后像继续核验；不做格式后重测。任何依赖/编译失败、日志不完整、旧反例不符或格式改变仍会拒绝。没有添加安装、替代库或虚构类型。

## 唯一可派发候选

- carrier：25cd4d8de4bda444aaa02bf683d91349e6980096
- helper：db90c0f9afa19c367eff2b560e120671a962a147
- wrapper：26a06bdd2d4614a1a63efacc451adc3b3e320d82
- INPUT：480b6f4f4f84905aa90f98b2dc2f60f80b330777（877202 B）
- REQUEST：f08acba65e03f04077308863c817e47a9adc18a5（967127 B）
- root：/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v3
- key：ndu-r24-parameter-request-bounds-v3-fe01233837a4-b9ea02f19bbe

原始 REQUEST.stdin 与 INPUT 全字节一致，禁止重生或换旧key。完整旧v1、v2实际失败仍归档。实际v3编译、语义方法、formatter和全原件资格验收全部待 ROOT，不能以本次纯JS重放代替。

## 独立读取的第一手文档

- https://github.com/rust-lang/rust/blob/1.96.0/compiler/rustc_metadata/src/rmeta/encoder.rs
- https://github.com/rust-lang/rust/blob/1.96.0/compiler/rustc_data_structures/src/memmap.rs
- https://man7.org/linux/man-pages/man2/getrlimit.2.html ：AS限制虚拟地址空间，可使映射失败。
- https://man7.org/linux/man-pages/man2/getrusage.2.html ：Linux maxRSS单位和子进程最大值范围。
- https://docs.kernel.org/admin-guide/cgroup-v2.html ：memory.max覆盖cgroup记账内存，某些分配失败不触发OOM kill。

本 peer 仅普通 Git 读写与纯 JavaScript 复验；无 H/native/模型调用、无 refs 变更。
