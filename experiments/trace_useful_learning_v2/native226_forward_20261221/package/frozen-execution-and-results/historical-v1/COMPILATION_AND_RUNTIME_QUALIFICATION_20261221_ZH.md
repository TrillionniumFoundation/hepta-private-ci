# Native226 执行资格：编译、运行环境与唯一事件边界

## 当前状态

本包是已审原源码候选的执行资格包。原候选的 29 个文件完全保持原字，原 SOURCE_FREEZE 的 SHA256 为 408cb325f0b700e5ce2d03ae80adb2f9a5c7705baa2e5115ee0f513026123019。其文档中“尚未编译”描述的是当时源码冻结阶段，作为历史状态保留；本说明新增实际编译结果，不回写原记录。

本次已经完成一次明确的 standalone compile-only 构建。**模型二进制尚未执行，没有新的 CE，没有启动 96 前向事件。** 最终执行仍等 root 全文审阅本包并明确授权；冻结文件不自行授予模型执行权限。

拟执行身份仍为 p15-native226-fixed-sse-round0-d01ae8c518bc-v1；不存在第二组候选、重拟合或重选面。四 Cell 的选面固定为 3/3/2/3，原 32 条样本和顺序不变。

## 资源选择与真实范围

使用 ROG 独立目录 /home/qian-qi/hepta-p15-native226-d01ae8c518bc-v1。目录为本任务新建，不使用 Cargo、C75 源或任何已退役 target、编译缓存。实际资源探测 job 1a29de18386-d253-a814 以 exit 0 结束；当时 MemAvailable 为 52,419,870,720 B，磁盘可用 298,410,442,752 B，CPU affinity 为 0..31。科学执行前将再次实时准入，要求 MemAvailable 至少 1 GiB、可用磁盘至少 256 MiB，并固定到仍可用的 CPU 0。历史快照不代替这次实时检查。

官方 hepta-colab-account 和 hepta-kaggle-account 入口在当前 ROG PATH 中实际存在，已经记录其文件身份；不作“Colab/Kaggle 全不可用”断言。之前容量实例的 task key 不满足该私有任务输入绑定，且已正常释放，不能改 key/profile 或把私有输入嵌入公开代码来复用。当前任务没有再申请云资源、没有调整任何资源 profile。依照 root 已给的小型独立 ROG 路径授权完成编译与本执行准备。科学执行仍使用相同私有输入权限。

## 实际编译

构建 job 1a29de407d3-d253-a873，真实 exit 0：

rustc 路径：/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc

命令：rustc --edition=2024 -O native226.rs -o <独立 build-v1/native226>

编译器为 rustc 1.95.0 (59807616e 2026-04-14)，LLVM 22.1.2。完整版本、命令、源前后核验、stdout/stderr、退出及 readelf 元数据均在 build/。未使用 target-cpu=native 或 fast-math。41 条 unused/dead-code 警告来自保留的完整参考模块；全部原日志保留，没有为消除警告改变被审源码。

实际编译墙钟 1.4750311591196805 秒；child user CPU 1.079151 秒、system CPU 0.089149 秒，共 1.168300 秒；最大 RSS 183680 KiB。编译单独预算为 CPU 180 秒、wall 240 秒、AS 2 GiB、单文件 128 MiB；外层实际使用 1 CPU、1 GiB memory。它不是随后科学事件的 512 MiB/60 秒预算，也不计成模型性能。

实际 ELF 为 4,531,888 B，SHA256 71f50d7425c4f0d0ed8b9458acc12b5238d5b0ff1e58d27e097047e0f08f9352。在本包 bin/native226 中原字复制。编译前后 29 个源码/输入文件全部相同，合计 1,236,924 B。一次 status 查询在工具 dispatch 前被消息打断；随后只查询同一 job，未重新构建。

## 实际 runtime 冻结

runtime/ 中保存原 RUNTIME_PINNED_V1.json。系统为 Linux x86_64，glibc 2.43；实际 Python 为 /usr/bin/python3.14，版本 3.14.4。Python 主文件、导入的非冻结标准库模块、所映射 native 库，ELF 的 loader、libgcc_s/libm/libc 和 /etc/ld.so.cache 均保存完整 SHA256。加载器 --list job 1a29de6e992-d253-a8c9 真实 exit 0；它只解析依赖，不调用程序 main/constructors，没有模型工作。

运行器必须用 Python 参数 -I -S -B -X pycache_prefix=/dev/null；不使用第三方库、NumPy 或 BLAS。启动时和成功结束后重核文件及原有 runtime pins；原生进程的环境仅为 PATH=/usr/bin:/bin、LANG/LC_ALL=C.UTF-8、TZ=UTC。发现 ld.so.preload、未冻结的新 native mapping、运行时或源码变化即拒绝。普通文件哈希复验是此次执行环境的可复核记录，不声称硬件远程证明或抗恶意管理员能力。

本包准备期间只允许 Python 源 compile()、隔离 import/运行时文件核验等无模型动作。实际准备回执会列出这些动作的退出码。不得以 metadata-only 资格检查替代真正 32 例的零扩展模型资格。

## 执行器及预算

run_once_v1.py 只接受显式执行标志和 root 核定的 EXECUTION_FREEZE SHA256。未来的 execution-v1 必须不存在；创建后任何准入失败也消耗该尝试，不清目录、不自动重试。

H 外层拟用 1 CPU、MemoryMax 512 MiB、115 秒；内部固定 CPU affinity 0，parent/child 地址空间上限各 512 MiB，单文件 4 MiB，总科学输出 32 MiB。整个事件 wall guard 为 90 秒，父/子合计 CPU 在 59.5 秒触发提前停止，为原 60 秒预算留控制余量；同时保留 kernel 每进程 CPU hard limit，child 按剩余整数秒收紧。只停止本次已知 PID；原生代码不启动子进程。最终小型收尾文件成本由 H 的完整外层 job 另行记录，不隐藏在模型墙钟中。

科学运行本身不调用任何编译器、shell、优化器、目标生成器或网络。一次 child 启动后由其按已审协议完成全部基线/嵌入资格，再运行固定编辑向量。成功的执行可以得到负向 CE 分类；负结果不会触发重跑。原生数值拒绝按协议保留每个固定样本的前缀，继续其余既定样本；完整均值保持 null，不能改报成功子集均值。

正常完整输出数值 22,665,776 B；JSON、CSV、日志、回执和 manifest 均计入 32 MiB。执行器为收尾控制文件预留 1 MiB。输入、源码和 4.5 MB ELF 是执行准备资产，另列大小，不冒充科学输出。

## 输出核验不会增加科学事件

check_outputs_v1.py 在原生 child 退出之后，只读取已经保存的字节和标量记录：

1. 核对原166、嵌入226、编辑226、选定92，所有实际 gain floor、134项冻结与新增项的位级身份；
2. 核对 32×81 个实际 parity 记录和原执行顺序，确认全部基线/零扩展通过之后才进入编辑；
3. 检查每个实际保存数组的 shape/有限值和样本/标签身份，核对 lower 状态与 controls 原字；保留失败前缀，不填补缺失终态；
4. 核对保存的预测、初始优先的 argmax、同顺序 CE 累加、全样本分类和原计数，不重新计算 CE、不重建 P15 特征、不调用 law；
5. 写完整 READBACK、逐项 checks、全文件 SHA manifest。最终源与 runtime 再核。

这些读回工作和成本属于本事件的证据收尾，不是独立科学样本、额外前向或参数求解。未完成 native RESULT 时只能报告保存的进度和文件，不推算成 96 个已完成前向。中断、内存或输出限制失败同样保存 H 原日志与实际前缀。

完整路径的实际调用预算仍为 96 前向、7,680 网络步、128 初始化、61,440 完成 Cell-law 更新、460,800 P15 特征乘积。部分失败内部工作明确未知；源公式的完成步计数不替代指令计数。

## 结果解释仍保持原范围

原 SSE 事件已经证明：同一保存设计上四个实际合法 binary64 P15 向量的精确 SSE 上界均低于旧8维无约束下界。这个正结果不是新的模型质量结论。此独立 native226 事件专门检验固定编辑在真实动态路径能否转化为任务改进。

这里采用新的226参数研究profile，所有实时23列来自旧原生状态，不读取 teacher-forced X、目标y或sample ID作特征。没有生产模型注册/发布/采用，也不扩张原166参数授权。结果只涉及已暴露的32条任务与固定80步；无新holdout、无全局稳定证明、无通用BP时间优势。
