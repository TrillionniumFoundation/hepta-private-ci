# R11 执行、身份与结果口径补充

本文件细化既有 PROTOCOL；全部源码、门、样本和资源须冻结并经根代理审阅后才释放一次执行。当前源码准备没有调用 FIELD 构造器或原生算子。

## 三个独立阶段

- 构造阶段仅一次 construct 和一次独立 actual-byte audit，共用 60 秒科学截止；外层从准备开始至归档成功至多 90 秒。parent 128 MiB、worker 384 MiB，同一逻辑 CPU，总 512 MiB。
- HIA 阶段只有一个候选、一个 canonical shared emit。必需的编码检查会由服务重新推导对象/字节，这项实际成本保留，不能记作免费或独立编译器精化证明。context 120 秒、native 30 秒、768 MiB，具体配置见 HIA_PLAN.json；不 adopt slot。
- 独立原生阶段一次固定面板，180 秒科学、240 秒完整外层；parent 256 MiB、worker 512 MiB、最多一个 guard 256 MiB，同一逻辑 CPU，总 1 GiB。guard 顺序执行，每个 10 秒墙钟、3/5 秒软/硬 CPU。HIA 服务实际 native/VM 次数另从完整回执报告，不能用“两项 workload”替代次数。

run_isolated.py 默认只 inspect；--execute 才创建唯一工作目录和管道 gate。已有目录拒绝重放。源 manifest、FIELD 与原生 build manifest 均按 SHA 绑定；阶段结果、源前后身份、父/子内存及 CPU、启动状态、每次 gate 和原始输出均归档。归档大于 32 MiB 或全阶段超过外层上限也拒绝总体接受。

worker 和 guard 实际设置并 GET 读回 PR_SET_PDEATHSIG=SIGKILL；握手比较父进程 PID/PGID/start_ticks 的前后值与预期 owner。外包装为自己设 subreaper，只回收自身 worker 组内的已领养子进程。Popen 的尝试、返回句柄、未知状态分开；尝试后无句柄时，reaped 记 null，不能从 child=None 推断零启动。描述符关闭异常逐项记录，继续终止与回收。只有确认终态和 reap 才通过资源门。

负对照保存共享输出的全部 32 字节（8 字节实际输出及两侧保护区）。只有已发 gate 的原调用发生 SIGABRT、全部 32 字节未变、原子进程已 reap 才通过；SIGSEGV、超时、非零 ABI status 或普通错误都不代替 Core checked guard 的证据。输入表和输出不别名。

## 一致性和成本边界

service.py 只消费实际哈希绑定的表与 ELF，表经 memfd seal 和只读 mmap 固定；它不执行编译或宿主数值回退。实际 borrowed-buffer 返回 u64 高 32 位是 ABI 状态、低 32 位是 Core u32，合法调用必须整个字为零。唯一正常消费者位于新启动的 owned worker，ELF 映像释放延迟到该 worker 的确认退出；table mapping 和 memfd 描述符单独收尾。

性能输入进一步明确为 128 个等宽区间中点 x=16*(j+0.5)/128。四条声明实现路径各 128 次预热、5 轮×128 次计时，循环换序，逐轮保留。公开原生入口包括 Python 合同与记录开销，预打包 ABI 路径也含 ctypes/FFI；宿主 F64 和准确整数参考是源码给定实现。它们不代表强向量化宿主基线或整网训练速度。

最小正次正规样本的精确原多项式误差可能含超过 CPython 默认十进制整数字数限制的分子/分母。资格用 numerator_hex/denominator_hex 无损保存这类误差，另给仅供展示的 float；比较仍用 Fraction，未更改样本或容差，没有调大全局解释器限制。

## 值接口、导数与存储

本资格只给反馈值。Q58 程序是整数/位级函数，机器输入输出量化后不是连续可微 g；对该程序直接做 AD 不能充当理想连续算子的导数。用于 BP 时必须另外引用理想算子或独立验证过的导数接口，本轮不增加梯度面板。共享端点只保证实多项式值连续，片间及 L=16 饱和处不默认一阶导数连续；Lipschitz 漂移与 Itô 观测是不同用途，后者若有一阶导数跳跃须处理局部时项或明确停止/拼接。值误差不能推出导数误差。

实际表 26,456 字节 = 64 字节 header + 158×8 字节坐标 + 158×8 字节共享端点 + 157×19×8 字节系数。相同布局的 F64 坐标、端点、系数表也是 26,456 字节。相对 6,858,811 字节原 FIELD JSON 的缩小主要去除了文本与证明记录，不能称为同比例模型权重压缩。

build_payload.py 仅将冻结字节无损压缩并绑定逐文件摘要，以避免重演旧 R8 明文传输过大的准入失败；传输不是新的科学计算。云端仍须 fresh HeptaRuntime Colab/Kaggle 正式 plan。pre-submit 拒绝与 UNKNOWN 不混同；未知提交只恢复原身份，不补跑。
