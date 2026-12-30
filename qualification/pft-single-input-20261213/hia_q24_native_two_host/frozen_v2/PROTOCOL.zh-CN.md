# 同一 ELF 的真实两宿主 Q24 分片资格：预注册 v1

## 1. 目标、已知基线和本轮边界

本轮只关闭一个具体实现缺口：已有两宿主分片的每项整数乘积由 Python 计算；现把这些乘积和逐前缀累加改为同一份已验证的 HIA 原生循环，并把两机实际返回的原始整数交给原生 wide finalizer。它不重新运行模型、不更新任何模型权重、不训练新模型，也不把同一操作者管理的两机称为独立运营者或公共去中心化训练。

固定输入源为 b8cc0561807c4c3e4e98cadd1871edd2a89d6843 的五个 hepta-parity 文件。它们共有 20 个 case，300 个输出行，其中 260 个 action 与 40 个辅助输出。512 列分为 ROG 的 [0,256) 和 ai395 的 [256,512)，各机调用原生 partial 300 次；ROG 收到两个实际收据后，调用原生 finalizer 300 次。计划合计 900 次原生函数调用、153600 项整数乘积。计划数与实际完成记录数必须分别报告。

直接复用已运行的 ELF 字节，不在目标机重新编译：

- SHA256：7757261f0ddaaf2b78c11ec26b3a44c9250436d8878c216e2bc9342f65ae9f2d，17952 字节。
- 原来源冻结提交：728d7600971bf1f726c33960dbe7e243834218d9。
- 原来源 freeze SHA256：222ed8310b7c122be6ff79391c143750c6d6179e59a2d27e649a01f2ea3a54f8。
- 已发布的单机原始结果提交：31d84c564d700a3fdf2957966e4b345c6a2b314e。
- 原结果 1039 项通过属于前一实验，不计作本轮两机执行；旧 Core、build、ELF 与结果不覆盖。

这份 ELF 来自已核验的 installed source 894d2dfce54ff25271b8de2c18c902394484d5cc 与 implementation 1fd7feedfd68a0cc4f1aec1ba053d7066505817bfe2366a0ca8db1dfb7617873。它通过既有 borrowed-bytes source API 生成。服务标量 profile 的声明、旧 dafd797 比较快照与这份实际编译来源保持区分；没有修改线上服务导出规则。直接机器码、无 LLVM/汇编器不等于编译器自举，外部 GNU ld 和 Python 主机编译器仍属于前一构建的可信基础。

## 2. 数学和 ABI 合同

Q=2^24，输入与权重的绝对值均不超过 8Q=2^27。单项乘积绝对值不超过 2^54，每个 k≤256 的前缀累加绝对值不超过 k·2^54≤2^62。因此先域检查、再 checked i64 乘法和 checked i64 加法具有足够整数范围。每片不加 bias、不除 Q、不舍入。

两个正极端 partial 可合到 2^63，不能先进行普通 i64 相加。既有 wide finalizer 使用精确商余数与符号修正，使结果等于对 left+right+bias·Q 只作一次向零截断。bias 的绝对值不超过 8Q，整个合法域输出绝对值不超过 2^39+2^27。worker 不会分别截断后再求和。

Python 只负责构造和持有活的 ctypes 缓冲区、序列化、哈希、收据校验和计时。全部 256 项 MAC 都在 ELF 中执行，不在 Python 逐项索引后调用标量乘法冒充原生循环。partial 的 borrowed ABI 为三个 (pointer,u64 byte-length) 参数加 n，共七个 SysV 字；返回 u64 的高 32 位为 ABI 状态、低 32 位为 Core 状态。每行有两个 2048 字节只读输入和一个 8 字节独占输出，前后分别加 16 字节 canary。

现有 ABI guard 检查范围长度、非空 NULL、地址加法溢出及涉及 mutable 区间的重叠。真实 allocation 的生存期、无并发写、可读性和输出独占由冻结 host bridge 保证；这些数值 guard 本身不是内存来源或异步生命周期证明。原生 Core 拒绝应不写输出。本轮使用合法 fixture；畸形 ABI 和极端域已经在旧资格中执行，不重复旧 1039 或 2837 用例。

## 3. 预检与宿主绑定

先在原 ROG、ai395 做只读 ABI/机器身份观察和自有临时目录内 4096 字节写/fsync/readback。两机 /tmp 与 /dev/shm 的原预检明确出现 EDQUOT，原收据保留，不能抹成从未失败。之后按 root 指示只在各自 /run/user/1000 新自有目录测试，双方写入、同步、回读与自有文件清理通过，noexec=false；新测试没有加载 candidate、没有 native 调用。

plan.json 固定两个 configured host、机器身份哈希、hostname 哈希、Python 可执行文件哈希、64 位小端 x86_64/Linux 条件和成功预检原 job。worker 与聚合器在加载 ELF 前重新核对这些身份。两个机器身份哈希不同，加上分别绑定的 operator host/job，构成本轮不同宿主的操作证据；这不是对物理硬件或独立运营者的远程证明。

ELF 的静态检查为 ELF64 x86_64 little-endian ET_DYN，依赖 libc.so.6 / GLIBC_2.2.5。实际 CDLL 载入仍可能失败；此类失败必须记录，不能把预检推断当载入成功。所有科学源、输入、ABI、计划、collector 与 freeze 先推 Git，随后才可启动科学任务。预检变化是在科学执行前处理存储适配，不根据计算结果选宿主或重挑样本。

## 4. 输入与基线隔离

prepare_inputs.py 只做文件校验、原上下文重建、切片和跨旧收据对账，不计算新的 Python MAC，不加载 ELF。完整 weights 布局是前 (actions+2)·512 个矩阵元素，后接 (actions+2) 个 bias；不是每行尾列 bias。

两个 worker 包只带各自 256 列特征与权重、完整原上下文的哈希和 slice binding，不带 expected raw、最终 score 或 bias 数值。它们不读取 oracle。已知 fixtures 本来公开且宿主同操作者可访问其他文件，因此本轮只承诺冻结程序和输入包的数据边界，不声称操作系统层 oracle 访问隔离。ROG 的聚合包在 worker 收据形成后单独部署，不将 coordinator.json 放入 worker 包。

既有 Rust-compatible 编码保持不变：CellHead、generation、encoder、input/feature、矩阵、尾部 bias 和列索引 digest。仅新实验 work_request_id 独立，request binding 重新计算；prepare 同时核对原 Python 收据中旧 request 的精确 context/slice。每个 partial 还绑定本轮 freeze、worker/native-bridge/bindings 源码、输入文件和 ELF 哈希。原字符串大整数不经过 JavaScript JSON 数值往返。

旧两宿主 Python raw receipts、已发布单机 archived_cases 与旧 aggregate 三方一致才可冻结本轮 oracle。聚合器只比较这些保存值，不重新算 Python MAC。原 260 native action score 和 40 auxiliary=0 原样使用，没有调参、换 case 或挑结果。

## 5. 实际执行、传输与聚合

一台宿主一个固定 worker 身份：

1. 将该 phase 的冻结包 create-only 上传到 plan 指定的用户运行目录。记录原始包的字节数、SHA256、远端 readback/version、完整控制器 RPC 起止与 elapsed。
2. 独立解包，拒绝路径逃逸、symlink、重复项和不同内容；部署目录也 create-only。再次按 freeze 全部核对该 phase 文件、native SHA 与当前 host 身份。
3. root 发布 freeze 并审阅通过后，使用 plan 模板与最终 freeze 前 12 位生成唯一 idempotency key，启动一次 run_phase.py。得到 durable job 后只观察原身份；launch_unknown 不能换 key 重投。
4. worker 从实际返回值构成 300 条原生观察和 20 个 case 的 raw receipt；逐条 stdout 先保留实际 status、输入前后 hash、canary/output bytes、raw value 和 ctypes 计时，再检查其合约。中途异常保留已有记录，不生成完整成功收据。
5. 用绑定原版本的完整分块读取取得两个原始 receipt，校验全文件 SHA。把 ai395 原始 receipt 字节实际传至 ROG 独立 incoming 目录，做远端 SHA/readback。不能由 coordinator、旧 oracle 或另一片代算替代。ROG 左收据同样按实际原文件 SHA 绑定。
6. ROG aggregate 的 CLI 显式传入两份原始 receipt 文件 SHA。它验证份数、左右列覆盖、不同宿主、源/请求/版本、head/feature/bias/slice、ELF/bridge/source 身份、每条原生观察和全部 600 个保存 raw 值，随后才加载 ELF 做 300 次 wide finalize。
7. 每行只能调用一次 finalizer，bias 一次、最终截断一次。若任何 score 或辅助输出与保存 oracle 不同，立即保留该实际记录并失败，不补算或替换。

JSON sha256 封装是完整性标识，不是节点签名、通用 Byzantine 证明或防止恶意宿主伪造的执行证明。这里信任同一操作者的冻结进程与可追溯原 job。源码、ELF 和原始完整输出公开后可做独立复核。

## 6. 13 项逻辑负例

聚合器在任何 finalizer 调用之前，对实际收据的副本进行有限逻辑复演：错误 source、request、freeze、ELF、columns、worker source、head、feature、worker bias 归属、重复片、缺片、隐藏 raw bias 与 coordinator bias。每个案例要求预注册的明确拒绝码。

这些副本不是另一次远端节点执行，不计入科学 native 调用，也不能声称经历真实恶意节点。隐藏 raw bias 的拒绝明确依赖已知 fixture raw oracle；未把这种测试外推为任意未知模型输出的可验证计算。

## 7. 证据与失败处理

使用已发布 collector_v2_1/collector.py 的原字节，SHA256 为 05da40e65cbf8d5652a6cad21ff56746d697181a4d59d7561c015cdfcee8a023。每 phase 仅一子进程，60 秒上限；intent、started、原始 stdout/stderr、异常、结果、journal 按已有 collector 合同写入，不自动重试。

不能保证在 EDQUOT/ENOSPC/EIO 或断电时仍成功落盘。存储失败必须阻止完整完成结论；外层 operator 原状态/日志继续按原 job 观察。失败时 observed_native_call_records 表示已经写出的完成调用记录下界，total_native_calls 保持 null，不能把没有日志的最后一次潜在调用说成从未发生。成功时必须有恰好 300 条调用观察、一个正确 summary、完整 receipt 内容与 stream 一致、子进程 exit 0 和 collector passed。

保留每 phase 的完整原件以及传输/操作记录。原 bootstrap、解包、worker、aggregate 任务各有独立身份，并清楚区分非科学部署与科学调用。任何 unknown 不自动替换、掩盖或计零成本。

## 8. 时间、通信量与结论规则

记录每个实际 RPC 的控制器开始/结束毫秒与总耗时，标明包含队列、SSH 和工具开销，不叫纯网络 RTT。字节流实际读取、上传、压缩包、receipt、日志分别累计；重读及失败传输仍计入真实操作成本。若某项没有记录，则写 unknown，不由文件大小推断网络带宽。

宿主分别报告 Python import 之后准备、CDLL load、原生 ctypes 调用和含序列化/证据输出的循环时间；driver 另报子进程/collector 总时间。ctypes 调用时间包含 FFI，不等于纯内核耗时。host 时钟不用于跨机直接相减；只有控制器同一时钟用于串行编排跨度。离线源审查、旧单机资格、存储失败预检与实际三阶段执行分别列出。

没有预设加速倍数或速度门。若 600 原生 raw 与保存 Python raw 全一致，300 原生终结输出与旧 native oracle 全一致，且两个真实宿主收据和实际传输均闭合，则仅得出：本固定 20-case/512-column/同操作者双宿主资格下，原 Python MAC 已由同一 HIA ELF 的 native MAC 替代，并正确跨机合并。不能由此推出端到端大模型训练加速、独立运营者容错、全训练 HIA 化或原研究所有 blocker 已闭合。

## 准备阶段后继记录

初次本地准备把 native.py 与 native.so 放在同目录，Python 导入优先选择扩展库，因缺少 PyInit_native 失败。history/preparation_v1 保留源文件与完整 stdout/stderr；PREPARATION_HISTORY.json 绑定初稿全部文件。该次 loader 尝试不能写成从未加载 candidate，但没有进入 Q24 入口，也未提交两宿主科学任务。当前版本把 Python 桥接模块改为 native_bridge.py，ELF、fixture、宿主及科学门槛均未改变。只有本后继生成的 freeze 经发布与独立审阅后方可执行。
