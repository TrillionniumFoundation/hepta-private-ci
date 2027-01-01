# Native88 Colab 运输 R2：独立静态终审

## 结论与固定对象

对未引用 tree 96e8ea93134d3d80b22d622a6558b1a753e6dde8 的 R2 终审通过，当前范围内没有剩余 must-fix。原 V1 的两项失败留存问题在执行前得到修正；V1 原件和首次审阅记录仍单独保存。本结论仅是源码、字节封装、字段和预算审阅，不是 Python 资格、网络取得、模型运行或正常 provider 终态。

最终入口为 native88_colab_transport_v2/NATIVE88_COLAB_ENTRY.py，blob 0052868fd14734643f2174792b2267db6d3c95eb，248289 B，SHA256 297c50a9d08cc2c9dae98011f57b4605a5483f524f25be422f2cb88cdb5cd298。模板 blob 5a16735c0bde52dbafacb5a176f5839ed958b559，25912 B，SHA256 ecfc2ce739260264c5627f8c6d0ac7768a30460b3cdf00f2920cfd5d8a0e2f4c。协议 blob 80dff1f374cefec0e0a314c75c719b73d7d2c8b2，7890 B，SHA256 5a08a81489035d32cc4d92533c79f27c41e8b2840f425be23778f7e64d7b896e。

全文阅读最终471行模板、完整差分、协议、输出界、freeze、plan、资产及字节构建记录。入口较模板唯一增加两个固定字面量；按 source-only B85 还原与 ZIP_STORED 独立解析核验，没有 import 或执行任何嵌入 Python。

## 1. 版本差分与原科学封装

V1→R2 的7个 unified-diff hunk，新增38行、移除19行，按旧模板精确应用后逐字等于最终模板。变化限定为：固定原 parent_new32 NPZ URL、source 内嵌编码改 B85、运输 receipt cap、外来 metadata/错误/hostname 界、原 native receipt canonical 门、独立文件/stdout 留存。原21件科学源码完全不变。

最终 PAYLOAD 为222317字符；独立仅字节解码得到177853 B，SHA256 35eea42bd335353ad705781b33e495dd8142b8f89bd9fc58273674fc0a6a1a08，与原 ZIP blob 5d6ca5a1536e2353a7344390d10f7604b8f29bbd 相符。独立检查 EOCD、21个唯一 central/local 条目、ZIP_STORED、regular-file mode、无多余字段/注释、size/offset、每成员 CRC32 与 SHA256。21个成员逐项吻合原 SOURCE_FREEZE_V1.json 的20条 pin 加 freeze 自身，解包文本总175203 B。原 source freeze 2989 B/SHA d3ae179f84a937f5254d9ac7fcb1c630294ca61269b886b199421af687cd87d5 保持。

R2 freeze 的9件文本逐项核 bytes/SHA。35项新清单/资产/边界元数据核对通过，另26项 ZIP/成员核对通过以及精确 patch 重建通过；这些是完整性核查，不是新增科学测试。最终入口248289<262144，剩余13855 B；所有可执行代码仍在正常 source cap 之内，没有转移为伪装数据输入。

V1阶段两次有界 Git 读取失败仍保留：UTF8-only 工具拒绝 binary blob，以及用 unreferenced tree 作为 contents commit ref 的404。R2通过已有UTF8入口闭合完整ZIP字节核查，不把V1当时仅manifest检查改写成已读binary。作者的 replacement-string 字面替换失败、说明组装 structuredClone 不可用也保留为字节准备历史；不计为模型或Python执行。

## 2. 两项失败留存问题闭合

V1 receipt 超128KiB时仅留identity，且 metadata.version 的无限长原字符串先进入结果，不能证明完整输出总落在旧cap内。R2在存版本值前要求 exact str、ASCII、长度≤128；不合格值只留下固定包名、有限type、字符长度和拒绝标志。错误type/reason_type ASCII化后≤80，code<120且受字符门；errno为signed32、HTTP诊断status为100…599 exact int。hostname ASCII≤253；HF最多4 redirect，query不记录。原native receipt≤65536，解析后必须与原indent canonical编码逐字相同，然后只投影固定15个字段。

最终完整compact receipt cap为524288 B，超限不再用hash替代原件。在冻结Linux/CPython标准返回合同下，native投影受到原65536 B完整canonical文本界，固定URL、有限动作计数、5个版本、4个redirect、固定archive roster及最多3个顶层错误都有独立长度界。作者的全体分配516096 B低于524288；本审阅不依赖紧的单个模型8192 B估计：即让5个hostname全按最坏JSON转义并放宽模型record到16384 B，加8个非模型各4096 B，也只有49152 B，仍在其资产总预算73728 B之内。原native投影另取393216 B保守余量已经宽于真实canonical子树。PREPARATION在native投影出现前写，完整记录仍执行65536 B门。不存在未准入无限字符串直接纳入最终JSON的旧路径。

V1把OP写入和stdout放同一try。R2分别处理：OP文件write/flush/fsync失败后追加有限错误，completed=false、status=failed_receipt_publication，标注原artifact可能partial/outdated，重新完整编码并重新检查cap；随后独立尝试完整stdout write/flush。没有覆盖或删除失败文件，没有digest-only降级。stdout也失败时退出1。强杀、磁盘、管道或最终序列化资源故障不能被声称已完整保全，正常任务的终态与收取证据仍必要。

## 3. 正常 stdout 容量与实际收取

不能由32MiB artifact预算推断stdout容量。已由greedy保留并全文读取的部署 resource_profiles.py（14926 B/SHA c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa）明确PUBLIC_ML为600s、32MiB artifacts、8MiB output；hepta_compute_base.py（144607 B/SHA63ec061e19a68196d5fa691f6f81b85565a27551aaf1a5bf987bacc4e8da902f）正常collect从offset0按16384 B分页，最多1024页，逐页verified/base64 SHA/cursor/总量检查，到EOF后才atomic_write并标complete。本审阅使用既有精确部署观察，没有重新H探测。

原outer最多65536 B加运输524288 B，为589824 B，低于8388608 B。原科学child日志写入文件并归archive，不再次灌入父stdout。provider可能另有初始化输出，不能假定为零，实际仍受自己的output门和完整EOF/SHA验证。补充只读当前Git的remote_runner/read实现支持“分页限额不是只保留前缀”这一解释，但没有将该Git main版本冒充已部署版本。

因此本次源码可以尝试完整stdout备份；并不保证实际写出、持久化或collect已完成。固定OP artifact是主要收取对象。如果文件失败且完整stdout没有可靠回收，结论必须是failed/retention incomplete，不重试来掩盖缺口。

## 4. 资产取得与真实科学入口

9项资产共35276036 B，逐项与原科学protocol的bytes/SHA一致；模型28143920 B，其他7132116 B。parent_new32_npz固定到a732f142957284c691ca03f1a6ee24aef2d876a9的原字节副本。该文件、本次候选rows及baseline内容均未在本审阅解码；所有资产HTTP实际可达和全量pin通过仍须新任务证明。

8个非模型先成功，模型最后；每项一次逻辑取得，无range/resume/retry。Git raw不跟redirect；HF沿固定HTTPS域最多4个手动redirect。受准备deadline和socket≤10s约束，定长加1读取、全SHA、落盘再读/重哈希全部通过后才形成输入manifest并进入原outer。

文件以最终asset名create-only写入，不是rename原子提交。失败partial留在自有assets目录；原prefix SHA与返回写字节有记录，但资产和partial不在声明的results ZIP里，不能称其已永久收取。有效输入barrier保证partial不被当合格输入启动科学。实际系统写入却未返回的尾部不在已返回字节计数中，不能伪称物理I/O全知。

同PID导入并调用原joint_native_outer.main一次；原outer自身唯一Popen仍拥有原科学child和wait4/cleanup。transport.scientific_completed使用原outer.completed，包含来源、资源、终态及错误接受条件；原child scientific_completed仍存native_terminal。质量门通过独立于实验完成，必须保留scientific_gates_passed；0exit不推出目标/保护全通过。原88 forward/680 positions最大值、软件锁、1候选、模型load与restoration合同不变，新32点仍是已曝光开发保护，不是新留出。

## 5. 资源、打包与费用

准备30s、原outer550s alarm、原cleanup5s、打包10s及最终595s成功准入线保留。父500/510 CPU是同PID累计，含准备，不因进入outer而归零；child450/460 CPU、480s wall、8GiB AS、单核nice≥15、FSIZE等原门不变。正常600s profile是最终外部限制，不能把阶段数字相加就承诺每个finally/阻塞/最终刷出的独立硬截止。AS不是RSS。

archive最多实际16个既有文件（原LIMITS12+OUTER_RECEIPT1+运输metadata3），代码仍门控≤20。成功与普通失败都尝试保留原native.stdout/stderr、RESULTS、存在的EXCEPTION、四阶段NPZ等白名单，加原source ZIP/INPUT_PATHS/PREPARATION。未生成文件不伪造；非regular/超界或读取失败令transport失败，某些publication异常仍可能阻止完整归档。原科学24MiB aggregate、1.5MiB metadata和各日志/文件门独立不变。新ZIP≤27262976 B，OP≤524288 B，合计27787264<33554432；35MB取得资产不重复塞入archive。

transport self成本截止最终receipt序列化前；准备、native父段、运输父段重叠，不相加。原wait4 child费用另列；无handle或native未可靠返回保留UNKNOWN。body字节非TLS/DNS/headers流量；provider金额、服务完整CPU/RSS无证据则null。此次新获取/失败费用不能抹入先前实验，旧UNKNOWN请求保持原身份与状态。

## 6. 本审阅实际范围与下一证据

本审阅执行的是Git文本读取、源码字节B85/ZIP完整性核验、hash/CRC、JSON清单与统一diff检查。没有执行transport、Python decoder/import/compile、任何模型/forward、数值数组、NPZ、科学资格、H/SDK/auth/normal plan或ref修改。未增加测试套件。

Root已获得精确入口与静态通过结论。若沿正常准入执行，仍须分别保存stage身份、plan/execute终态、cloud_stopped、artifact与stdout EOF/SHA、collect/release、原native质量门及失败/partial费用。静态通过不替代这些未来真实观察。
