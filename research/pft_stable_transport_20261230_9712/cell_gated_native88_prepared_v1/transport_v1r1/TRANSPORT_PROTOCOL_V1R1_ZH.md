# 冻结 Cell 门控参数场：普通 Colab 运输 V1R1

状态：仅源码和字节封装；本包未运行 Python、分词、门查询、NPZ 数值解码、模型、HIA、云计划或科学任务。科学源码树 42a2f8bc277c7f7ce74e346c7b389720867f2db3 的 16 文件保持原字节；Root 与 interval 的完整静态审阅已通过。独立 peer 树 d8a2ee3ff60e4f66bfd78ee7d3946f057f551c46 不等同实际运行。

## 1. 唯一新请求与正常准入

request_id 为 pft971240-cell-gated-native88-colab-v1。Root 在 rog 以 create-only、0600 写入 /home/qian-qi/pft971240-cell-gated-native88-colab-v1.py，按 SOURCE_STAGE_V1R1.json 核 regular file、完整长度/SHA 和 version 后才调用 NORMAL_PLAN_REQUEST_V1R1.json。最终源 221170 B / SHA256 642433d7d48be5e528770c66ac2bf8b47b9339c1ac0e329daec9db3e15239cdf，小于原 262144 B cap。

正常 provider=colab、accelerator=cpu、timeout=600、profile=public-ml-600s-work1g-art32m-v1；合同 SHA ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc。使用默认正常资源选择，不指定账号，不改 profile、guard、安装或历史 UNKNOWN。源内任务目录 pft971240_cell_gated_native88_v1 在 provider 当前工作目录 create-only。

新 plan 只有已知成功才进入同一 request 的正常 execute。execute 不接受 --json；该旧 parser 失败仍保留，不能复制 plan-only flag。远端明确 terminal 且 cloud_stopped 才 collect；失败终态也收取。Root 已有已审普通 execute/collect argv。任何工具或阶段 UNKNOWN 只按原身份观察，不重发、换 key 或改源。当前未重新探测 readiness，不把旧任务成功当新分配保证。

## 2. 代码 ZIP 与 11 个明确数据输入

源码 ZIP_STORED 为 154899 B / adb5c3c5dfe73cc26f9e91e0d30fc4f7e78299b49b07e9d206011b84b34b2189。16 成员、未压缩 UTF8 总 152853 B，base85 193624 字符；入口只把同字节 ZIP 内嵌，全部可执行代码均计入 source cap。SOURCE_ZIP_MANIFEST_V1.json 给全部成员字节/SHA/CRC/offset；SOURCE_FREEZE_V1.json 为 2276 B / 8a882a9b4baff37e3113fa51af0ffa3db61a90a9116c6f54df73fcebaa01d6a0。普通解包检查 roster、regular mode、相对路径、无 extra/comment、STORED、逐成员完整 SHA，随后 create-only 写入。

PUBLIC_INPUTS_V1.json 固定 11 个公共资产，body 总 59645120 B。10 个 Git 文件固定提交 555dc279f7c0d20cae61f289b4c4a67a00626b02；checkpoint 固定 Hugging Face revision f1545025bb394553a7f4e547db0874886f05ef9c、28143920 B / 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。门体 7776 B 包含已冻结半径与原 W1 patch；没有重新构造候选或调整球。

资产顺序 gate_body、两份原结果、retention64 token 输入、teacher/free 原 NPZ、四份新64父候选 NPZ，最后 model。11 次 acquisition，每项一个完整 GET；仅 model 允许最多4个有界 HTTPS redirect，所以最多15次 HTTP open。无自动重试、Range、续传或旧 fetch 访问。只允许固定 Git HTTPS origin，model redirect 限官方 HF 域族；不保留签名 query。实际响应长度/SHA、完整本地重读均通过才准入模型。

这是一次新声明的公共数据获取，可能重复先前成功或未知 fetch 的字节成本；按本次实际记录单列，不能抹除历史费用。普通异常时 task/assets 下已写 prefix 保留，记录 returned/written bytes 和已写 prefix hash；它不是完整原子资产，绝不用于模型。partial 的最终磁盘持久性仍取决于实际写入/服务；原资产和 partial 不装进结果 ZIP，仅保留固定来源与计量。

## 3. 软件、进程与时间资源

运输先要求 Linux/little-endian、隔离且 -B；若原入口未满足则通过同 Python 的 -I -B exec 进入。只用标准库读取 frozen SOFTWARE_LOCK 的5包 metadata，与 Python3.13.18、x86_64及原版本逐值相等；这不导入 numpy/torch/transformers/safetensors。无 tokenizer 或配置下载，config 在受 source cap 的已冻结代码包内。

准备阶段 30 s SIGALRM，含源码拆包、软件 metadata、11资产/完整重读、INPUT_PATHS、PREPARATION 和 outer import。超时直接失败，不启动科学。随后同 PID 调用原 gated_native_outer.main 恰一次，只有该 outer 的原 Popen 可创建一个科学 child；不生成额外 supervisor。父 500/510 CPU 秒、AS8GiB、FSIZE32MiB、CORE0、NOFILE128、一核、nice至少15均只收紧继承上限，HOME 原值继承。父 CPU 从进程开始累计，准备成本不被重置；AS 不是 RSS 限额。

科学 child 原 450/460 CPU、480 wall；outer 550 s alarm，原 cleanup 最多5 s。最后打包10 s alarm；打包后要求从运输开始小于595 s。最终回执 serialization/write/stdout不在这个阶段计时的完整硬保证内，总体仍依正常600 s profile。未实测下载或模型时间；预算不足就保留失败，不扩限或重试。

transport self 与 native parent self CPU/wall 含重叠，不能相加；唯一 wait4 child成本另列。body字节不含TLS/DNS/header物理流量。provider/service CPU、RSS和价格若无原工具数据均 null。记录不把 setup、SHA、解包、6 NPZ/18数组/152参考行、全模型加载/完整head恢复当免费。

## 4. 科学调用与结果解释

仅原16文件中的driver实施科学：固定12 teacher +64已暴露开发保护 +4条真实递归、每条最多3步，80至88实际调用，正面必须88/1136。完整阶段positions为120+438+458+120。router只看当次真实最后hidden，复制3行后继续同一个50304×128完整Linear；没有第二body、第二head或3行GEMV替代。每个完整head调用选一个参数状态，仅评估最后位置。gold只在返回后比对。

科学门与阈值不改：teacher margin>=1，64保护<=1/5000且argmax，full-parent字节，4递归EOS与margin，真实hidden/所选整词表gold逐位，以及teacher选W1。负面科学可 completed；执行、来源、恢复、计数、库存不完整不能 completed。完整父76参数恢复和源/输入前后hash由原outer验。原retention64负结果继续保留，新64不变成未见测试集。离线byte选择不冒称native，这次是否native通过仅由新原始结果决定。

## 5. 原件留存、容量和失败

固定两artifact：pft971240_cell_gated_native88_v1/OPERATOR_RESULT.json 与 RESULTS_ARCHIVE.zip。运输 ZIP 原字节包含全部存在且合法的14种 native文件、outer receipt、PREPARATION.json、INPUT_PATHS.json、SOURCE_ARCHIVE.zip，最多18项。四原生NPZ最多17754984 B；native总cap24MiB、metadata cap1.5MiB（不含两日志），outer receipt128KiB。按全部上限，ZIP含头预留仍小于26MiB。archive cap26MiB + OP cap512KiB =27787264 B，小于正常artifact32MiB；work_file1GiB不变。

native LIMITS 包括 native.stdout/stderr、loader/exception、完整结果、forward/route events、gate trace、四NPZ。packing只读取原文件并ZIP_STORED，不数值重算。完成要求完整native库存、完整SHA、来源恢复和archive关闭重读身份。没有完整库存时终态失败；可能存在部分archive与原目录，记录不足不能推断缺文件不存在。资产不重复装入artifact。

OP full compact JSON最大512KiB，native完整receipt最大128KiB。外来package version严格128 ASCII字符、host253、redirect<=4、错误类型/errno/status有界；原outer投影字段从<=128KiB canonical JSON取子集，即使ASCII转义最多3倍原UTF8字节，再加固定11资产/计量/18member清单，保守<=480KiB。最终cap仍实际检查。科学trace不被复制到OP，仅原件装入ZIP。stdout总容量上界128+512=640KiB，低于先前固定正常PUBLIC_ML max_output_bytes8MiB；这只证明静态支持容量，不证明本次完整持久收取。

OP文件写异常会明确failed_receipt_publication，再独立尝试完整stdout/write+flush；不会只保留digest并称成功。stdout失败、磁盘满、SIGKILL或provider失联不能保证存在完整原件。正常collect须核日志EOF/cursor/SHA及两artifact完整长度/SHA、cloud stopped与release；没有完整收取则retention未闭合，不自动再算。native outer自己的128KiB硬cap失败可只留下明确retention_incomplete的身份摘要，不能据它给scientific completed。

## 6. 本次交付验证范围

只进行了UTF8/SHA、ZIP_STORED成员封装、base85字节往返和静态全文审读。entry精确等于模板加固定ZIP_PIN/PAYLOAD；23处模板替换可逐字恢复已接受native88 R2模板。没有本次Python语法/导入/控制执行，没有重复原资格。所有Git对象未引用；Root负责发布和唯一正常请求。

## 7. V1 字节构造缺陷与 R1 修复

原 V1 tree966295d69c8897ece33fc2b1b23f83534d7491fe及225154B/8c42cb…入口保留，从未暂存或派发。原JS String.replace的字符串replacement会解释base85中的$&/$`/$'，造成第二模板片段进入PAYLOAD。原全量Git读回只能证明已上传错误字节，原“同builder重建一致”不能证明入口正确；该独立性主张撤回。

R1仅将入口文本生成改成函数replacement，并以完全独立的marker index/slice直接拼接再比较。随后从最终入口逐行提取恰一个ZIP_PIN、恰一个PAYLOAD；193624字符全部属于Python标准b85字母表且无换行/引号/反斜杠。用独立实现从这份提取串解码154899B，核完整固定SHA及16个成员的原UTF8字节。entry与模板都469行；没有执行Python语法检查、导入或科学。模板、source ZIP、16科学源、预算、输入URL/阈值完全不改。仅入口pin及相应请求/协议/冻结修订；request/key仍未使用。
