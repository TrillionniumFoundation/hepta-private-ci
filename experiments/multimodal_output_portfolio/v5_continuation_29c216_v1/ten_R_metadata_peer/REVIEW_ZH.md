# V5 十列回放／环境观察元数据：独立增量源码审阅

## 结论与固定身份

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 在下列完整阅读和原字继承范围内，未发现必须修改本次冻结源的确定阻断。可据此进行 source-only 安装；可选 observer 需要真实准备原件；prepare-ten 必须等待两次真实成功 F 及原 58b6 同点五列结果，并完整核验其所消费原件。此结论不确认任何未来 R、模型更新、质量改善或完整大归档已通过。

受审源为 runtime_hia_desktop_replay_metadata_v5，SOURCE_MANIFEST.json 5913 字节，SHA256 90c92e181e5ba801a0887e236a7090e731ca82f5d3831887bf0a64474b7aa0b0；38 payload。SOURCE_ORIGINALS.zip 为 127919 字节、39 成员、SHA256 9870a67ddf1990cb2d67688fa306109d43e8bc437dcdd25e12c207e69a6ed699。DELIVERY.original.zip 为 395611 字节、48 成员、SHA256 49fbecd2a2a305a16b6c96a308c9b40bfb51ed2a49c22952daf726e6c4f5e037。

独立标准库检查实际完成 403 个身份／结构关系、16 源 Python AST、1 installer AST。两 ZIP 全部成员的命名空间、完整 EOF、CRC、SHA 与盘上原字均核同。没有导入或调用作者的 helper、classifier、reader、模型、目标、native；没有 H 或 Git ref 写入。METADATA.json 及 metadata_check.EXEC.original.json 是实际检查原件，不是作者报告的转述。

## 阅读范围与版本差分

本轮全文读取八个变更的活跃 Python：ENTRY.py、controls/BUILD_METADATA_INPUT.py、source/rm_contract.py、rm_normal.py、rm_desktop.py、rm_point.py、rm_build.py、rm_observe.py。另全文复读 rm_sources.py、rm_io.py、source 外 INSTALL_SOURCE.py、完整安装器差分、PROTOCOL_ZH.md、INPUT_CONTRACT.json、HANDOFF.json、ROOT_EXECUTION_SEQUENCE.json 及 V5 接口／静态元数据。逐文件身份和范围列在 READ_SCOPE.json。

旧 31 payload 中 20 件逐字继承、11 件改变；11 件为上述八个活跃 Python 与三个正文／输入／来源文件。rm_graph.py、rm_sources.py、rm_io.py、四个 inert Python 与 CLASS_REGISTRY 均与旧 V4 原件相同。rm_graph 与四个 inert 模块本轮采用先前全文审阅加本轮完整字节继承，未声称又做了一轮全文语义阅读。旧 V4 peer 的可恢复全文以工具返回快照保存在 supplement；这不是对丢失旧 ZIP 的身份重建。完整 V4_TO_V5.patch 原件保留，本轮语义覆盖依据各变更文件全文及独立旧新比较。

本地重连清空了旧 /dev/shm，本轮报告、原件及检查结果存于 workspace 的独立目录；源不改。之前 offline 时尚未完成的检查，到本次实际执行后才记为 PASS。

## 三层身份不混同

执行 provider 为 V5：08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a。环境仍由 V4 准备：026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145，原 job 1a2bcb607c7-49c7-8869，1787 字节准备 binding SHA256 384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb。Python 保持原 V4 shared_environment_v1/venv/bin/python。同点数学源仍为 58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353。

rm_desktop.preparation 先检查旧准备四份真实 normal，再通过新版 provider admission 同时核当前 V5 源与实际 V4 准备来源。不得将旧 prepare 改标为 V5。BUILD_METADATA_INPUT 使用先保存的 PREPARATION_BINDING.original.json 形成后续输入，避免二次读原路径时发生漂移。源模板中的未来原件仍须真实填写，serializer 本身不制造正常成功。

元数据新命名空间是 ndu-desktop-replay-metadata-29c21622-v5；模型 F/R 使用 projection-v5。旧 rm_io 的文件清单序列化 schema 字样按原字继承，不替代上述执行源身份。

## 正常终态与 stderr 的实际边界

rm_normal 保全 request/start/status/logs 原件，使用 canonical start.job.id，核真实请求的 cwd、executable、args、key、资源与正常状态。成功门在解释 stderr 之前：退出 0、complete/durable、完整两流、无取消／超时／retry。failed F 不能因进度条可分类而变为成功。

只有明确 F02/F03 的 forward_unit 分支启用 V5 unit_stderr_profile。函数按完整行比较为 3599 字节，SHA256 d67ca26429d06ad03d0b56d75fa5f514f01992956560067a8b0e8e84f821ce90，与真实 V5 producer 原字相同；AST source-segment 不含尾 LF 的 3598 字节身份另列，二者没有混用。分类只接纳该固定 loading 进度文法与 1376 完成计数，不允许 warning、traceback、ANSI 或剩余未分类字节。完整 stderr 不擦除、不重写。prepare、point、R 仍保持原空 stderr 门。

这闭合旧“F 允许产生原进度条但消费者无条件空 stderr”的接口冲突，范围是新版本的明确文法。没有据此放宽失败状态，也没有声称任意非空 stderr 安全。

## Observer：可复用环境证据，资源仍须当前采样

observe-environment 只需真实 preparation，不需先执行 F 或同点。它检查当前 Python、NumPy、core、39 包 metadata、11 个选定 implementation 文件与原库存一致，读取 /proc 等资源原件。不会导入 Torch、模型或目标正文。

该观察认证选定文件与实际运行边界，不是整个 venv／全部模型再次全字读回。其 MemAvailable、PSI、load、disk 等是时间点观察，不是未来资源保留。已有 b38e81bf 原环境观察可作为同一准备环境的历史证据；原资源时间戳不得冒称新采样，同点入口仍重核实际 Python／NumPy／core。该 observer 是可选步骤，无需仅为版本标签重复运行。

## Prepare-ten：原五列因果链保持

两 F 各自完整 source、normal、outer archive、typed 词与 ticket 通过继承的 saved-only admission/readback。每 F 的 42 captures、44 frames、12 named／4 foundation 数是源上合同，本片没有执行这些函数。保全的共享 W 为 F32 原字，两行都须与对应 ticket 一致；job、session、journal 不可混用。

point 一侧检查真实 binding、request、root review、input identity、source before/after、process、retention close 与固定计数。同点源仍是 58b6，当前 provider MF 为 V5 的 8218 字节原件。七项 root flags 是来源方对原件审阅的显式声明；本消费者检查其存在、值与引用，不自行计算后填 true，也不把它们提升为本工具已独立完成全 25 GiB 大档审计。

PointArchive 的实际范围是完整 ZIP 中央命名空间，加上每个被消费成员的完整 EOF／CRC／SHA 和 standalone 原字一致。未消费的大档正文没有在此重新全哈希；源中与文稿均明示这点。实际 whole-archive 来源由 root 的独立准入另绑定。

保留五个 global、十个 common、十个 boundary、十个 bound-row 的完整 ACK、phase、label、sequence、run identity。每个 30720 F64 seed 的原字、dtype、shape 与对应行／列／ticket 关联，包含 signed-zero，不用 JSON 数字近似替代。J、H_T、H_I、H_A、H_V 不混列，不另平均或重复 context 权重。inert 图比较对数组／词保持原严格类型；JSON metadata 的 list/tuple 投影只在已声明 canonical 层使用。

输出十份独立 CONTROL 请求及 expected R binding/request，按两行×五列独立 cwd/key。未来 R job 为 null；元数据成功只说明原输入和未来请求接线完成。后续每个 R 必须由 root 单独启动并保存四 normal。两行每列的实际部分梯度应直接相加，无额外除 2。这里没有把固定 hard score 的条件梯度变成 codec 导数，也没有执行任何参数更新。

## 保存、资源与安装控制

rm_io 原字继承：工作超时先锁定同一绝对 closing 截止再抛 WorkExpired；SIGXCPU 进入保全；硬截止 os._exit(124)，不会取消计时或在 finally 中延长资源。硬终止只保证已耐久前缀，不虚称完整归档。ENTRY 的成功合取包括 result 非空、error 为空、closing_errors 为空、归档完成及未过期；receipt 和终端输出仍在同一绝对截止内。

observer 为 work60+close30、wall90、CPU80/85、AS512MiB；prepare-ten 为300+60、wall360、CPU240/270、AS1GiB；normal 分别120/420。声明的元数据读取1536MiB、保存256MiB、单文件128MiB、4096件、ZIP272MiB均为限制，原 F／prep reader 的读取另计；不能据此宣称实际峰值或性能。旧 source 没有被静默缩减以适配限额。

installer 源 6741 字节／71123cdb387009d176d8d2c8bdfba089a938e6e4a855fe3284191ffa634a0cc5。正式 request 为177831字节／12e7582bf6081b9381f1a464c07ebe13cd61245485960d65d109d6267ae59fbf；使用真实 stdin，嵌入 ZIP 与 installer 全文均核同，未沿用旧 stdin_text。保留 R1 except 的 ok=False／passed=False 与最终 error 为空合取；39 源对象只 create-only 或同字核验，不执行模型。安装180+60/240秒、normal300，CPU120/150、AS1GiB。此为源码层请求正确性，不是新的 H schema 实际调用或安装成功证明。

## 实际状态与下一步

截至本报告封存，root 已报告 V5 两次 F 实际 succeeded0/full/durable：F02 stdout360／stderr389 字节；F03 stdout360／stderr379 字节。此处明确记为根提供的实际状态更新，本片没有取代其正在完成的 full typed／ZIP 独立验收。旧 V4 两 F exit1 的 metadata list/tuple 失败保留，不被新状态追改。

本次准入支持：root 安装本消费者；在真实输入齐全时运行可选 observe 或 prepare-ten；读回其原件后才启动十 R。当前未报告新的同点／十 R／端点更新成功。本报告不给质量提升、自然 holdout、完整网络梯度、性能优势或全部研究阻断关闭的结论。

