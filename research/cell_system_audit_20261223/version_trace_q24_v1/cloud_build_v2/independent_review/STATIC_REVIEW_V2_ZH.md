# 版本迹 Colab 构建包装：独立静态审阅 V1 与 V2 闭合

结论：**V1 两项执行前问题已由 V2 窄修闭合；V2 为 GO_STATIC_WITH_LIMITS。** 这是源码/资源/原件链审阅，不是运行授权，不是构建或应用资格结果。reviewer /root/neuroscience 没有执行 wrapper、生成器、compiler/app f0 或模型，也未分配云资源、读取正式数据或改变 Git refs。另行获批的 B2 已有原件收档与本 HIA 审阅无执行关系。

## 1. 实际读取的身份与范围

完整读取 V1 wrapper 280 行、合同、pending inputs、manifest 与静态写入器；完整读取 V2 wrapper 303 行、V1_TO_V2.diff、合同与 manifest。另复用先前已全文审阅的固定 build.py、b3_transport.py、17 源及220+6名册，并实际读取原 render BUILD_RESULT/RENDER_PACKAGE/云准备说明。

- V1 wrapper：15864 B，95a25d6094457170e2bc5e47c20f48f02b40617e67dcbf98267e71d143e4e2f5。
- V2 wrapper：17321 B，c90346012518c77b6468bc8413a7dbb7a8477ffc6fd54ea681951201cac37f8a。
- V2 manifest：1425 B，e4cd3a6ef298b0c1430aed59539981ada566e52de45da43980276ada9cdead86。
- 精确差异：9303 B，66956eba405107f166ef437cd8ecfd46fa302b3228808d0137928f9b3dae5a38。
- V2 合同：4961 B，0693fb9fd2baf1b7a00eaf24aa12227a207d951dd6d630d6ab6e4ca1de9fed6a。
- 原科学 manifest：f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03。
- 原 render receipt：1411 B，425fe3e879016649ca6acddbded3a40ab9d2e5544ee3c550b6d0001f15305a9a。

原 render receipt 明确是一次 render、compiler_f0=[0,0]、application_f0=0；不能解释成机器码已构建。V2 diff 不包含17个科学源或三输入包的改动；此前实际读取的候选 pins 继续是审阅基线。完整 source/manifest 再核仍属于实际执行入口与 root 独立核验。

## 2. V1 发现及 V2 具体闭合

### 2.1 异常 BUILD 的后代未知不能归零

V1 finally 只查看 COMPILER_BEFORE_CALL：当标记不存在即记 [0,0]。但 subprocess.run 的 timeout 只直接 kill/wait builder，并未证明潜在 B3 孙进程已经结束。在 builder 已派发 B3、后者尚未写 marker 的窗口，原逻辑会错误缩小调用区间。

V2 在尝试 BUILD 前设置 build_attempted；只要曾尝试或已有 marker，初始区间就是 [0,1]。只有尚未尝试且无 marker 才是 [0,0]。这也允许将“保存 BEGIN 前的保守已尝试”记为 UNKNOWN，而不是猜测是否进入 native。异常后代 quiescence 明确为未主张，原失败不会因后来读到一个返回而转成成功。

新的 confirmed_compiler_return 只将完整原返回提升至 [1,1]：检查完整非负 u64、abi_status/high32 与 core_u32/low32 一致、固定 B3 和本次 prepared 身份、source_unchanged、原1MiB output/workspace容量及完整输出 hash。返回本身可以代表一次失败的编译；该函数只确认一次返回，没有越权把原失败当 PASS。真正构建 PASS 仍经过原 builder 的严格成功状态/输出/object/link 校验。

### 2.2 期限判门与记录使用同一观察

V1 先采 timely，随后又采 observed；在边界上可能 PASS 而记录 observed>=deadline。V2 改为一次 observed，同时生成 timely 与记录字段，明确拒绝等于截止。该问题源级闭合，无新增测试。

终端样本在最终 RESULT 写出后；其后 terminal 文件写出、print、进程退出并不在这个样本内。V2 合同已明确这段尾部依赖真实 provider 终态，不能把300s样本门说成“整个进程最后字节必在300s内”。缺失/超时/取消的外层终态仍不得接受。

## 3. 其余具体检查

输入三包为78863、1300028、75493 B，总1454384 B；加 root GO 最大16384 B 后为1470768 B，低于声明8MiB私有输入总界。解包固定24/256/5成员、唯一名字、普通相对文件、拒绝父路径/绝对路径/链接、单成员≤4MiB及各包展开界。外层真实 private-input manifest 必须绑定 GO 精确 bytes/SHA；当前 pending inputs 明确不能用于执行，wrapper 内几项 JSON 字段不能替代真实授权。

实际工具包括 Python/ld/readelf/objdump，先记录路径/hash/继承限额、affinity/nice 和覆盖键名，再拒绝不合条件环境。wrapper 不修改 rlimit。要求父 FSIZE=4MiB、CORE=0，AS/CPU/NOFILE为声明范围、单CPU affinity、nice≥15；不把它称为整个树精确 cgroup 峰值。固定 B3 transport 仍逐项保持/降低到 CPU10s、AS256MiB、STACK8MiB、FSIZE1MiB、NOFILE32、CORE0，若继承 FSIZE 不足1MiB先失败，未提升 soft/hard。

唯一源码入口是 build.py --stage build；使用原三件 render 字节和原receipt，未再次 render。builder≤120s，原 B3≤20s、linker version≤10s、link≤30s；两个只读工具各≤15s；每条命令由原300s截止剩余量裁剪并保留30s收尾，起点不刷新。子过程保留平台进程组，没有新session逃离终止控制。超时保留失败，不重试、不自动换账号或 profile。

构建成功须原 compiler 完整u64 ABI、输出容量/身份/源未变、object检查与link成功。wrapper 再核 ELF64 little-endian/x86_64/ET_DYN、readelf 无 DT_NEEDED、实际library身份和工具/原输入末端身份。应用f0为0；编译器f0与应用f0不是同一计数。

objdump 只生成实际对象反汇编和 FRAME_REVIEW_INPUT。此记录明确 PENDING、application_execution_authorized=false；没有自动最大栈结论。之后的220应用调用必须另有绑定本轮 library/object/program/反汇编和实际 frame/call-path 上界的资格授权。

原件包最多4096普通文件、逻辑32MiB，压缩包≤32MiB；固定连续八片、每片≤4MiB、重拼字节相等。11个最终交付包括八片、成员清单、最终RESULT和TERMINAL。归档前结果不是最终归档/期限门；八片也不能任选一片代表完整包。异常有后代活动时只能保留当刻可得 partial，不能把一次非原子 rglob/read 当完整静止文件系统快照。

## 4. 保留的执行前提与明确限制

尚需冻结实际 root build GO、完整 private-input manifest、HeptaRuntime本次计划/资源状态与精确执行身份。之前准备说明中的 Colab ready/无active与Kaggle HTTP_ERROR均只是当时观测，不是以后可分配保证。wrapper 的环境检查若失败应如实保留，不以静态通过代替实际平台兼容。

本审阅只允许认为 V2 包装逻辑可进入 root 的最终执行审查；没有代发 build。最终接受至少需要原 provider 权威成功终态、原 wrapper RESULT 与同样本 TERMINAL 成功、固定1次 compiler 返回、本次object/library身份和完整原件。以后应用资格还另需实际栈门，不从编译成功自动推出。

原 V1 的两个问题和原字节保留。V2 没有修改算术、220+6名册、B1/B2学习方法、参数、原历史失败或任何 Git refs。静态闭合不意味着本内核已经产生学习效用或 RSI。
