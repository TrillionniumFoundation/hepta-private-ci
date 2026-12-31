# 单次真实仿射求解的生命周期与打包独立审阅（V1／V1R1）

## 1. 结论与审阅对象

**V1 的读回计数缺口已由 V1R1 的五处缩进变更闭合。本轮未发现其余需要先改源的生命周期或打包阻断。** 该结论限于指定源码的静态准入：不能据此宣布 128×44、k=3 的真实有理求解已完成，也不能把 byte-only 构建成功当作核心调用成功。

原始十文件树为 `7156c93ebfc9dac785b9a3b4a89fcb99c6cd20f8`；完整十四文件树为 `b1e901b152fdc3939479bfaca895757fb255781b`。已逐项确认前者十件在后者中保持原 blob，完整十四件的 SHA256／长度见随附身份表。V1R1 仅另存三份修订源码及修订 manifest、说明，旧 V1 保留。

本次全文阅读 operator、builder、driver、spec、既有 cleanup，以及协议、README、操作上界、manifest 和状态文件。输入适配器仅阅读导入／计数入口与最终返回接口；其详细数值变换由另一独立审阅覆盖。本轮对旧三核心核验原 SHA 并核接线，沿用此前对相同字节的数学审阅，不把它写成新执行或第二次数值资格。没有运行 builder、被审 Python、资格、核心、模型、NPZ、云任务或正常 H 操作。仅进行了文本读取、文件身份计算和精确文本差异比较。

### 固定范围

研究对象是既有封存输入给出的 d=128、m=44、k=3 固定仿射约束，一次有理参考调用，四个物理行块在一个进程中串行处理。它不重新生成模型特征，不重跑原模型调用，不新建候选，不表示多机通信收益。源中仍固定 input bit cap=2048、result bit cap=32768、work cap=1,500,000；静态主要工作上界不替代实际位宽、CPU、内存或输出门。

## 2. V1 失败计数缺口与 R1 精确修补

原三个读取辅助函数在 `with os.fdopen(...)` 正常退出后才累计已返回的字节；driver/operator 还在那里累计 returned 调用。若 read 已返回而上下文退出／关闭抛错，数据已读这一事实会丢失，但整体失败仍被捕获。该问题是失败成本账本不完整，不是数据身份验证被跳过。

本次将每个 R1 全文与对应 V1 全文逐行比较，行数不变，全部变化恰为下表五行各增加四个前导空格；没有其他代码字符变化：

| 文件 | 行 | 变更 |
|---|---:|---|
| source/affine_actual_run.py | 62–63 | bytes_read、reads_returned 移入 with，紧接 read |
| affine_colab_operator.py.in | 79–80 | returned、bytes 移入 with，紧接 read |
| build_affine_colab_bundle.py | 66 | bytes 移入 with，紧接 read |

validated／completed 的位置保持在关闭成功及长度／身份检查之后。因此失败时能够同时表达“read 返回过数据”和“整个读取未完成验证”，不把二者混为一谈。该修改没有改变读取内容、输出、数学、预算、核心、cleanup 或科学阈值。

| R1 源 | 字节 | SHA256 |
|---|---:|---|
| driver | 19201 | e9f0025a814ac0ce06b3226e133621a95ec367158099f3719f6fd8718a442ee7 |
| operator | 21926 | a81b9ec13103bb78b63083d4d919818b1212bcf7c667387ef98f298cd964309b |
| builder | 12717 | 0c63fd1540f2f522bb56bfe5c49fca4eb50001bd0d66f16ee848357d9adb7856 |
| R1 manifest | 2748 | e8e73a31eac937f5d7df5c2969345c076fd1a711519af1baf7bd75445d7a16c0 |

manifest 的原十二文件集合不变，仅上述三件长度／SHA 更新，新增修订名和父 manifest SHA；其他字段保持原值。其 `prepared_no_execution` 和 builder=0 是创建时的冻结状态，后来的构建回执单独记录，不能用修改历史 manifest 的方法把后见结果回填为原先已知。

## 3. Builder：只处理字节的来源与生成链

builder 使用标准库读取、JSON 元数据解析、压缩和 base85 编码；源码未导入三核心、未执行嵌入代码，也未把封存 capsule 解成数值数组。模板替换不是 exec／eval／compile。它校验独立传入的 review manifest 身份，精确十二文件 roster，并从 manifest 核所有源码与文档字节。旧三核心和 cleanup 另有固定 SHA 门。

输入完整 JSON 固定为 86463 B／1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；其携带 capsule 固定为 42008 B／77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。构建仅核前者整文件与元数据身份，不声称已完成后者数值解码。

冻结对象绑定七份执行源、一个输入、协议、既有 core caps、问题形状和 review 身份。打包共十个成员，明确 regular-file／0600、固定时间戳、唯一平面路径，压缩源上限 196608 B，展开上限 1 MiB。完整实际入口另有 262144 B 门；不能只报告压缩 ZIP 的大小。

模板五个标记均须恰好出现一次；先替换整数／SHA 标记，再放入 base85 payload。构造对象为字符串和 ZIP 字节，未调用生成入口。输出目录与文件采用 create-only；四个输出随后逐字节读回。源／协议／输入／review 在 finally 后读，变更会使准备失败。生成正常请求只是草案，不代表 plan、execute、collect 已发生，也不授权重复派发。

初始参数解析或 create-only 目录创建在正式结果捕获范围外，若失败可能没有 BUILD_RECEIPT；在这些位置尚未发生子进程或核心调用。该范围应按外层实际命令终态记录，不补造成功回执。

## 4. Operator：来源、资源与唯一子进程

对应源码为 operator 的 read_bound／unpack／constrain／child_once／main；清理依赖是原 5292 B／68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。

### 解包与来源

入口先读自身身份，create-only 建任务目录；base85 长度、ZIP 大小、整包 SHA、十个唯一成员名、展开总量、单文件上限、加密标志和文件类型逐级校验。freeze 身份必须匹配编译进入口的值，并交叉绑定 review SHA、七源码／输入／协议集合。每个成员经过 ZIP 读取、长度和完整 SHA 后才写入。没有未知源回退路径。已有目录、额外成员、错身份或解包失败均不会转向另一份源码。

读取使用 O_NOFOLLOW／CLOEXEC、regular-file 检查及同一 FD 的前后 fstat；这限定了普通读取／变更检测的边界，不把 Python 应用层约束称为对恶意代码的安全沙箱。

### 资源与调用

唯一科学子进程使用当前解释器、`-I -B`、固定 driver／输入根／freeze 参数、DEVNULL stdin、独立 stdout/stderr 文件、新进程会话和最小环境。Popen 前记 attempted，获得句柄后记 started。源中没有重试分支。

| 项目 | 源码门及范围 |
|---|---|
| CPU | 子进程 soft=450 s，hard=460 s；不提高更低的继承上限 |
| 地址空间 | 子进程 536870912 B（512 MiB） |
| 文件上限 | 子进程 13631488 B（13 MiB）；对应单 witness 上限 |
| 其他 | core dump=0；NOFILE≤32；单一现有可用 CPU；nice 至少15 |
| operator 子进程 wall | 480 s，wait4 前后均检查迟到终态 |
| driver 内部 wall | 475 s 的剩余 alarm，按其启动时钟扣除已耗时间 |
| 清理 | 最多5 s，且有有限轮次上限；超限保持 unknown |
| stdout/stderr | 各65536 B；运行中监视，收取时再次核界 |
| 公共正常 profile | public-ml-600s-work1g-art32m-v1；固定 contract SHA，未更换 |

512 MiB 是 constrained child 的地址空间门，不是 Python 包装父进程加全部服务的合计 RSS。480 s 是 child 观察范围，不是全外壳壁钟；外壳还含前置准备、最多5 s清理、后读与打包。正常服务的600 s预算和实际终态必须另保留。

### 终态与未知分支

wait4 只观察该 owned child；终态判定核 PID 与退出／信号状态，记录返回的 rusage。deadline 后才观察到的退出仍会保留 wall 超时事实，不能因随后退出0而把超时抹去。cleanup 的 killpg 仅作用于该子进程会话；发送信号不等于已回收，最终须有 wait4 终态。

Popen attempted 但未取得句柄时，外层明确覆盖旧 helper 的缺省：terminal_unknown=true、cleanup_completed=false、完整 child CPU／RSS=null。没有尝试启动时可记0 CPU；已经启动而未得到终态时不能记0或重提另一 key。该对象身份与防重复语义未改。

已观察的 RUSAGE_CHILDREN 差值与 owned child 的 wait4 费用分列，不相加重复计量。旧 cleanup 的数学／代码字节未变，本次没有重跑其旧资格。

## 5. Driver 接线、失败留存与 offline 范围

driver 读取固定源码、freeze 和 metadata，核真实资源门后才进入唯一调用。手工从已核源码字节建立模块，并核 sys.modules 身份。核心调用前先写 CALL_INTENT，再记录 attempted；只有函数实际返回才加 returned。成功还须核心 trace completed=1、全部原约束通过及源前后身份不变。unreachable 有单独负结果，不能伪作成功或改问题继续求。

写 JSON 采用 create-only .partial、逐块写出前的大小门、实际写入字节计数、flush／close 后原子改名；未完成对象保留 partial。write、source-after、最终序列化或 stdout 失败均保留错误并使用非零退出。强制终止时只保留真正写出的部分，不能从内存中可能存在的数据推断完整 witness。

审计 hook 装在已冻结模块装载之后，之后仅允许指定十个来源的后读、四个输出的 create-only partial 与精确 rename；网络、子进程、删除、额外目录／原生及数值库导入被拒绝。装载前这段标准库与受信源本身也经全文静态检查，不含网络、模型、旧数组或 shell 调用。这里的可信边界仍是指定 Python 源和解释器，不是针对可任意修改解释器状态的敌对调用者。

本轮仅检查 inputs.prepare 与 driver 的接口及总范围：K/P/B/Y、binding、原 F32 rows 和 lineage 传给既有 audit_affine_lift；全部44原约束的判定由已冻结核心完成。42008 B capsule 的第六段虽参与全字节来源核验，却不作为本次求解数值输入，不能把这次参考核称为新留出评价。F32 stored rows 的残差检查不等于证明真实 cast、native forward 或候选最优性。

## 6. 归档与验收应同时满足的条件

六个 actual 工件上限相加为14581760 B。operator 把实际 payload、最多十个准备文件与 archive manifest 纳入预算，预留65536 B ZIP开销和262144 B operator回执；最多十七成员，ZIP_STORED、不使用 ZIP64，最终整包再读回核长度／SHA。这是显式原始字节上界，不依赖压缩率。总体上限16 MiB是所选正常32 MiB产物门内的进一步限制。

收取会区分 final 与 partial；二者同时存在则失败。prepare／解包在完整 roster 形成前失败时可能没有科学归档；这种情况以已知 attempted 和真实终态报告，不承诺任意失败都会生成完整 ZIP。

两个接收条件必须明确：

1. **正常 CLI 的权威 exit0 与完整 stdout 必须同时核对。** OPERATOR_RESULT 可能先写入“completed”，随后 stdout flush 失败导致程序 exit2；仅看文件中某个 completed=true 不足以接受。源码已有非零错误处理，接收者须使用实际终态，不把这种窗口解释成成功。
2. collector 为尽量保存失败现场会跳过未产生的可选文件，且没有单独逐项比较 summary 中 witness／trace 引用与 collected payload。因此实际成功交付仍须核 summary 所引用的必需工件、archive manifest、原成员与整包 SHA。正常、未受外界改动且 child exit0 的路径已由 driver 写出这些对象；本次静态审阅不冒充已收到未来 actual 工件。

这两项是终态与来源验收范围，不要求新增框架、重跑核心或扩大资格。

## 7. 成本口径与已存在构建回执

### 实际科学尚待观察的成本

已知终态时，owned child 的 wait4 CPU、wall 与 RSS 是包含该 Python 子进程完整生存期的观测，不应只取函数正文时钟。driver 的正文计时、operator 的正文计时、wait4 子进程费用属于不同、部分嵌套范围，不能简单求和。

operator 的父 CPU／wall 从导入后的起点到最终结果序列化前；不包含其全部导入／退出、最终 stdout、正常 H 服务、provider 分配／释放、网络传输或付费账单。self rusage 是进程累计观察，另有计量截止点。未知终态时完整 child 费用为 null，只能同时提供已经回收部分的观测。源码明确的 provider release／cloud stop／monetary 字段没有测得值，不能补0。

R1 保留已返回 read 的数据字节，但该账本仍不是所有物理 I/O、缓存命中、压缩内存拷贝、Fraction 内部临时整数和约分工作量。16932加法／16896乘法等准备账本、核心登记 work 和整个 Python 进程成本要分开。

### 只读取得的 R1 BUILD_RECEIPT

本 peer 读取的是 root 已产生的原回执，4784 B，SHA256 29fab9b34643666b264965f77706ec9164c5eb8e624727aa2c33566138fc4923；未自行执行构建，也未重新打开／运行其中生成的二进制 ZIP 或实际入口。回执报告：

| 项目 | 原回执值 |
|---|---|
| status | prepared；errors为空 |
| 读调用／字节 | attempted=32、completed=32；633085 B |
| 来源前后 | source_and_protocol_unchanged=true；input/review同身份 |
| SOURCE_BUNDLE.zip | 80559 B；cf12a839325cc46ed4ef2a16a4f9c7de5c417b14b4446c816dfa7cac7091194c |
| 完整生成入口 | 122747 B；dcc272e16d3327125f036c80c85b27a439e0d73c47489cc03b119d33a7cfb2b2 |
| ACTUAL_FREEZE.json | 2731 B；40da5c3b99834d27627fc7dbd6c40ac326c1bdee7af8ef8c1b8cf7da0b88af35 |
| 源展开字节 | 164556 B |
| body CPU／wall | 0.058632649 s／0.058632553 s，均截止最终序列化前 |
| 累计 self user／system CPU | 0.138339 s／0.091189 s；不与上一行再次相加 |
| self peak RSS | 17280 KiB |
| core／model／numeric array／NPZ | 均0 |

以上是原回执的观察，不是本 peer 对所有生成输出重新验字节的声明。最终 staging／readback／正常请求与实际回执仍由 root 负责。三源码和新 manifest 的实际字节已由本 peer 独立核对，不依赖回执代替。

原 V1 一次 byte-only 构建和一次前置 time 命令失败由 root 的修订说明保留；其说明记原 V1 cloud plan=0、qualification=0、science=0。R1 的随后构建有自己的回执，不能把旧 V1 擦成首轮完整通过。本 peer 没有取得真实核心子进程终态，因此不报告真实矩阵可达／不可达、实际位宽、输出大小或科学耗时。

## 8. 独立判定

- 接受 R1 的最小 I/O 计数修补；精确差异仅五行缩进，原三核心、cleanup、数学与资源预算未变。
- 接受本轮所审 builder／operator／driver 的固定来源、一次调用、未知终态、有限清理与产物预算接线；没有发现须另改源的剩余静态阻断。
- 数值主体由既有 exact core 与并行输入审阅承担；本报告未扩大为对模型、优化结果或多机性能的重新验收。
- 未来实际验收须保留权威退出、完整原输出、全部必需对象及其身份、source-after、wait4 费用和外层释放记录。失败、位宽超界、超时、partial 或 unknown 均为可接受的真实观测终态，不能换 key 自动重做并隐去原结果。
- 本报告与 R1 差异清单仅为本 Git 研究项目的静态同行审阅，保存在不接 ref 的不可变树中；没有修改任何分支、源文件或历史回执。

## 9. 引用与可核范围

主要来源为本报告首节固定两个 Git tree 内的 operator、builder、driver、spec、cleanup、EXECUTION_PROTOCOL、README 与 OPERATION_BOUND；每一份的原 blob、完整 SHA256、长度和实际阅读范围见 `READ_SOURCE_IDENTITIES_V1R1.json`。R1 的三源码、新 manifest、修订说明和构建回执另按原 SHA256 绑定；`R1_EXACT_DELTA_V1.json` 记录逐行差异及 manifest 比较结果。没有以目录枚举、作者“已通过”文字或 prepared 状态替代实际源码审读与终态证据。
