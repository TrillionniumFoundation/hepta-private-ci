# Active-mask 新源码独立同行审阅

## 结论与绑定范围

结论是 **ADMIT_NEW_SOURCE_ONLY_CONDITIONAL**：在本文实际读过的数学、ABI、录制、失败保全与执行边界中，未发现需要改动当前冻结 26 件新源码的确定阻断。这个结论允许根继续完成原字依赖组装与源码准入；它不批准尚不存在的完整运行时 manifest，不表示生产者、FD 或 saved reader 已执行成功。

本报告绑定作者 `repo_audit_active_mask_runner_recovered_v1_delivery/NEW_SOURCE_MANIFEST.json`：4110 B，SHA256 `adcef6048bd617fb592122d777f0100e8ac3012566cfd759d25c212c226e4efd`。新源码 26 件、174639 B；其中 Python 14 件。完整新源码 ZIP 为 67524 B、27 成员，SHA256 `e85e349af08f53e57d4da62e046c5543cfb1c8b490383d78d11ba114d6e3dd02`。不可变 Git blob 对照表 SHA256 为 `4c61df1d469a9105e88c25a863c234e1a2a3b04f9a096f32c9fff8688bb2e685`。

这不是完整旧依赖包的再次批准。组装器要求逐字继承 Joint R1 原 240 个 payload 及其 manifest，共 241 件，原 manifest SHA256 为 `a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4`；再原字复制该包的 INPUT_FILES 元数据。本文封口时这些依赖尚未在新 canonical 源根组装，完整 runtime manifest 的实际 SHA 仍为 null。按当前清单应得到 268 payload 加一个完整 manifest、130 Python；这只是对组装规则的计数，不能替代实际输出库存。

## 实际完成的静态核对

审阅者独立标准库检查执行了一次，共 129 个身份、ZIP 与语法检查通过。核对包括 26 件新文件的完整字节、SHA256、Git blob SHA1，27 个 ZIP 成员的完整内容、CRC、EOF，以及 14 件 Python 的 AST/compile-only、零警告。检查解释器是本地 Python 3.12.16，不冒称已在目标 Python 3.14 做实际源码资格。`STATIC_METADATA_RESULT.json` 原件为 23879 B，SHA256 `825dd85e6ed57d190cd38ea39d398b160b30cbe4883abad9c76569bd720d6b6f`。

完整新文件均已阅读全文。先前已读草稿中六件与最终版完全同字；另六件的完整差分已核，最终 `am_relations.py` 与 `verify_saved.py` 又分别全文复读。新 build/bind 两个入口以及全部协议、模板也全文读取。精确文件范围和继承依赖的限制单列于 READ_SCOPE.json。

最后一个 packet 字段疑点也已由原字来源闭合：`natural400_media.ObservedPacket` 的真正 dataclass 字段是 `memories, identity`，并非把 `memory_codec.Memory` 的属性当作字段。原配对 manifest `aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe` 绑定的 `natural400_media.py` 为 4464 B、SHA256 `6502f99ab3550cf5741b5cce79f2a2ea2744d27285554356bc39fec592a0a8fe`；登记表同样保存 ObservedPacket.identity。因此 inert probe request 的 `args[0]["identity"]` 有实际序列化字段依据。

所有上述工作均为读源码、解析元数据及 AST/compile；候选导入、生产者、reader、模型、FD、H、native、SMT 调用均为 0。SHA 和 Git blob 身份检查只是功能性完整性核对。

## 数学与实际调用接线

### 同一 parent 的真实 active 候选

`am_step.py` 对 mask 的每个 active mode 实际调用原 candidate forward；所有这些调用消费同一个 parent/composed cache，不把前一模态的 flow 结果当作后一模态的 parent。inactive mode 根本不进入候选调用。这里的“同时”指共同父状态的数学语义，不代表硬件并行。

状态明确分成物理 400 词 s、四个完整 raw 数组 R 和四个完整 output 数组 O。物理 s 在本 primitive 内原对象 carry。对 active mode 的 selected 坐标，记候选 raw 为 C、增益 g、持续时间 t：

\[
\alpha=1-e^{-gt},\quad \Delta=C-R,\quad R'=R+\alpha\Delta.
\]

实现使用 `-expm1(-g*t)`，numeric 新 output 为 `tanh(R')`，text output 为 R'。inactive 模态和 active 模态非 selected 坐标均分别 carry 原 raw 与原 output。numeric 的两组输入在一般局部输入域中独立；没有悄悄用 tanh(raw) 重建 inactive output。text 的 raw/output 相等关系和 FD 切向条件则明确保留。

mask 是固定离散输入，不对 mask 切换求导。active gain 限于 [1/64,63/64]，inactive gain 为 None，t 限于 [3/4,5/4]。本片不能据此声称 g=0 的任意连续控制资格，也不能把 inactive 分支的精确 carry 等同于所有 g→0 路径的数值测试。

### 完整反向与共享 readout

令 raw/output 种子分别为 \(\bar R',\bar O'\)，numeric 的 \(\chi'=1-\tanh^2(R')\)，text 的 \(\chi'=1\)。在 selected 坐标：

\[
\lambda=\bar R'+\chi'\bar O',\quad
\bar C=\alpha\lambda,\quad
\bar R=(1-\alpha)\lambda,\quad \bar O=0,
\]

\[
\bar g=t e^{-gt}\langle\lambda,\Delta\rangle,\qquad
\bar t=\sum_{m\in A}g_m e^{-g_mt}\langle\lambda_m,\Delta_m\rangle.
\]

inactive 与非 selected 坐标的 raw/output adjoints 分别 carry。原 candidate raw pullback 同时包括原 head 和新 residual 的 feature 链；没有仅反传 residual。各 active candidate 的 feature bars 按原 mode 顺序合并，非空 mask 仅调用一次共享 readout pullback，最终 physical bar 为原物理输出种子加 readout 返回的 full-state bar。空 mask 不调用 candidate PB 或 readout PB。

这是一套固定 mask、固定输入表示的解析局部 VJP。它不包含 encoder、离散 selected/missing 布局、hard codec、warmup 历史或整个 IEEE 舍入程序的导数。FD 只是固定方向与步长的有限经验核验，实际尚未执行，不能由源码推出全方向数值正确。

### 事前固定计数

| 成功路径部分 | forward | candidate | reverse | candidate PB | readout PB |
|---|---:|---:|---:|---:|---:|
| 16 masks × 2 rows 中心 | 32 | 64 | 32 | 64 | 30 |
| masks 5、10 × 2 rows × 5 组 × 两端 FD | 40 | 80 | 0 | 0 | 0 |
| inactive-owner 对照端点 | 4 | 8 | 0 | 0 | 0 |
| 总计 | 76 | 152 | 32 | 64 | 30 |

共 20 个 FD 比较；每模态 38 个 candidate、16 个 candidate PB；exp 与 expm1 各 152 次。方向为 generator 八块、active gain、duration、physical boundary 与独立 raw/output。epsilon=2^-15，绝对容差 2^-18、相对容差 2^-8，固定 seed=1。这些是源码计数，不是实际运行结果。

输入 Recorder 65、checkpoint 61、两行 warmup 各 44 named 调用单独保留。warmup 另有 10 个 candidate、32 ticks 和 4 次 composition；physical FD 另有 8 次重 composition。旧 driver/critic 控制块保持固定。实验只消费既有两行开发输入，不为本片读取新目标、N7、encoder 或执行 hard emit/native。

## 费用与工作向量

每行原 parent prefix 的代价由旧 dynamic_root、critic、current[0] 与 P=1/2000 组成；其中 parent 的 5 candidate、16 ticks、2 composition 不是免费隐去。新局部 forward cash 为 active 模态数乘 P，与连续 gain 无关。因此 mask0 无新增整块 candidate 费用，但仍保留已付 prefix；它不是免费即时 Stop。

工作向量把原 actuator 算术与新增 residual flow 分开。numeric 原候选每坐标包含 19 次乘法、20 次加法及一次 tanh；新增 flow 每 selected 坐标包含一次乘法、两次加法与 numeric 一次 tanh。text 完整 4×94×17 参数式的 6392 次乘/加单列。未调用的 finish 轴为 0，是调用语义而非删费。反向工作有独立计数，未声称训练免费。

这些规范计数不是处理器指令数、实际耗时或速度收益。不同 case 共享的已存在 parent 仍逐 case 报告其 prefix，不应把 case 账简单相加当作本次执行的真实重复 prefix 消费。这个 primitive 的控制/费用合同也不自动等同旧 B2 终端 NDU 目标。

## 保全、别名与消费者

### 完整原返回优先

request 在实际调用前保全；完整 return 在语义断言前保全。当前 flow 在逐坐标赋值时保存操作与坐标 progress；异常 prefix 的未赋值零尾明确标为 placeholder，不冒称实际算出的零。原始失败与成功 return 采用不同记录，不用一份摘要替代原返回。

原 typed 注册类、完整 dtype/shape/F64 字、signed zero、bytes 和容器别名仍保留。固定 stencil 首次完整保全，以后逐字段、数组与别名全比较；跨引用边界共享后代拒绝。沿用原 gain_dense 的纯标量 i64/f64 tuple 表示与 mapping-key 保护，同内容不同对象仍有不同实例。candidate 的引用复用只发生在真实 candidate 已计算且全比较之后，不跳过数学调用。

上述 alias 保证是每个完整 logical graph 及显式引用边界的保证，不应扩张成所有历史 capture 间都能恢复同一个 Python 指针。动态字段没有因 stencil/dense 复用而消失。

### saved reader 的闭包

`verify_saved.py` 先核 source、完整正常请求/START canonical job/status/logs、receipt、完整 ZIP、磁盘全集、INDEX、全部 CAS/stencil/dense/typed 图；然后才进行小投影与关系核验。不调用模型、codec、candidate、live restore 或旧目标路径。

完整 typed graph/alias 核过后，小投影移除关系检查不需要的重复大结构。它保留所需原 array 对象，不合并同字异实例。投影对 packet.identity 的读取已由真正 ObservedPacket 字段确认。保留对象的 heap 估计还追踪 ndarray.base / memoryview.obj，512MiB 是累积硬门。

最终因果 join 包含：case inputs→真实 forward request/return→probe request/return；各 candidate/exp/expm1 receipt；center reverse→其 forward/probe seeds；各 candidate PB 的原 request/return；30 个 shared readout PB 的原 return 与最终 diagnostic；保存 feature bars 按原序相加、八参数和 state carry/readout 的字级关联；FD endpoints 与中心 directional 报告的 saved 值关联。每类请求/返回及 events 子序列的固定计数也独立核。

这些关系检查中确有保存 F64 数组的加法、计数与比较。`new_scientific_or_numerical_calls=0` 应按这里的调用边界理解为零新候选/模型/求解/FD 重跑，不能误读为审计器连普通 saved-data 算术也完全不做。它不重新评价 tanh/exp、forward、VJP 或 DP。

完整图与最终全归档检查仍是一次实际 reader 必须完成的工作。本静审没有运行它，也没有把未来 76/32/152/64/30/20 当作已验收。

## 资源与失败退出

| 项目 | 明确门 |
|---|---|
| producer | work 3600 s；closing 600 s；absolute 4200 s；normal 4500 s |
| CPU / AS / 并行 | soft/hard 3900/4200 CPU s；AS 3GiB；1 CPU；nice 15；线程环境固定 1 |
| reader | wall 3600 s；CPU 3300/3500 s；AS 3GiB；输出 128MiB |
| 保存 | evidence 12GiB；unique raw 11.5GiB；ZIP 13GiB；开始 free 32GiB |
| 图 | max entries 8192；成功路径预计 ≤4096；per-graph node 2MiB；skeleton 8GiB；stencil 64MiB |
| 元数据 | source 32MiB；单文件 64MiB；report 32MiB；receipt 2MiB；INDEX 预留 64MiB |
| saved 小投影 | heap 512MiB；最多 2^21 被计对象节点 |

这些是明确的资源与失败门，不是已经测得可以完成的保证。数组、图节点、索引、持久化和 archive 都有实际累计检查；任何超门必须留下真实失败。原 Joint 16MiB skeleton 失败不被这份新源码追认为成功。它也不能直接进入 Colab 32/96MiB artifact 合同。

先前本人把 repeated HeadTape 误算为每次携带全部 head 权重，从而得出约 2.33GB 必然常驻的估算，是错误的。实际 HeadTape 保存 owner_identity 和其自身数组，并不内嵌全部 owner 权重；该估算已撤回，不作为扩容或拒绝依据。真实 peak RSS、AS、盘字与 wall 仍须实际门核对。

work 超时先锁存，再在抛出非 OSError 的专用异常前武装同一个 absolute closing deadline。finally 复用截止，不重新给 600 秒；deadline 到达采用 `os._exit(124)`，不会经 ZipFile/解释器 finalizer 继续无界收尾。完整进程与最终 receipt/index/archive 是合取门；中间 PROCESS 一度成功不代表最终 PASS。硬截止可能来不及生成最终 receipt，只能保留已 fsync 前缀与非零退出，不能补造收据或自动重试。

## 源码准备与仍待根完成的事项

`build_source_only.py` 只做标准库原字组装、完整身份、AST 与 ZIP 检查：固定旧 MF、240 payload+MF、26 新 blob、精确 INPUT_FILES 复制；不允许新文件覆盖 dependencies；目的目录 create-only。`prepare_install.py` 同样不运行候选，目标权限与 fsync 是实际工作，60 秒硬门不会保证其完成。若它超时，必须保留 partial 安装的事实而另做受控恢复，不能因为本地 AST 通过而追认目标安装成功。

preflight 只读既有固定输入文件及 NPZ 目录/头部，核 selected NPY≤14MiB、源和环境、空闲盘与地址空间前置门。它不导入 NumPy/候选、不替代科学权限。bind_controls 只根据根的真实 source/publication/preflight/review 写绑定与正常请求；模板的 actual/null 与授权 false 没有被本审填成成功。

根接续需要：完整继承包与 runtime MF 的实际组装验收；目标 Python 3.14 的全部源码资格；真实 preflight/请求/环境/授权；唯一实际固定矩阵；完整消费者与 normal/receipt/两档结果。这里没有新增实验矩阵、门、费用或权限要求，只列当前合同自身尚未实际满足的部分。

作者 REPORT_ZH 第 1 节仍保留源码在离线期间等待 SHA/AST 的写作时点说明；其后 final HANDOFF 和本次 129 项记录已经把“新 26 件”的身份与本地语法补齐。它不改变“旧 241 件完整组装、目标 Python 3.14、真实科学与 reader 尚待执行”的限制。原冻结文档不修改。

## 审阅处置

最终冻结源无需因本报告修改。已确认的草稿缺口——selected indices 身份、flow 异常 prefix、canonical START job、work timer 关闭窗口、readout 返回与完整 reverse 因果 join——均已在本报告绑定的新版本中闭合。仅接受明确的有限局部 profile；不声称端到端 NDU 训练、泛化改善、native/HIA 全图、hard codec 梯度或性能提升。

本报告与身份检查原件将单独创建不可变 Git blob，由根决定 tree/commit/ref；审阅者不修改任何原源码、Git refs 或真实实验原件。
