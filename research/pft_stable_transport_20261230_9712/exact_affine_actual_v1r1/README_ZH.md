# 128×44、3 行实际数据的精确仿射 lift：待审源码 V1

## 状态

本目录只准备源码、协议和静态预算。没有运行 Python import/AST/compile、builder、核心、资格、模型、NPZ 解码或云任务。实际 capsule 审计由根线程另行完成；本目录不重跑它。原四件 core/cleanup 与提交 784855b72a901ec361b1f5ffed3a4e91faa24383 逐字一致，不增加或重复任何资格 suite。

当前仅保存 Git 不可变 blob/tree，未提交 commit/ref。现有 Git 项目按 Library 技能的例外保留在仓库；不声称离线环境中已创建本地文件或 Library 包。根线程负责后续审阅、归档、正常准入与执行。

## 唯一实际输入

AFFINE_INPUT_V1.json 是唯一数据文件。原件 86463 B，SHA256 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；blob 2452d4ad33131196a4ec07ad93d9fdbd38faf1fa、原 tree 9267f7e60450650bb3a4e84a39106d5bb7b65d3f。已发布在：

https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a595a8cf93ef0ee04e141a52bad09b6bea21b979/research/pft_stable_transport_20261230_9712/kl_raw_array_audit_v1/actual/AFFINE_INPUT_V1.json

该原件固定实际 audit stdout/code、原 RESULTS、父 checkpoint/head 元数据、44 个前缀的 token/hidden 身份和完整 12×3 wanted_delta_f64。adapter 先核外层 SHA，再逐项检查 parent、dimension、列顺序、各 segment/row hash 及固定构造语义。这里核 source links，不重读原 checkpoint/NPZ。

capsule 共 42008 B，SHA256 77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。完整 base64 只作一次字节解码和完整 SHA 核验：

| 段 | offset / bytes | 本次用途 |
|---|---|---|
| teacher_hidden | 0 / 6144 | 12×128 F32 特征 |
| protect_hidden | 6144 / 16384 | 32×128 F32 特征 |
| original_rows | 22528 / 1536 | 原 3×128 权重 P |
| rows | 24064 / 1536 | 既存 3×128 权重 Y |
| row_ids | 25600 / 24 | 三个 I64：0、2502、4797 |
| parent_new32_hidden | 25624 / 16384 | 零数值解释、零使用；仍是已暴露开发数据 |

因此实际计划数值解码是 6400 个 finite F32、3 个 I64、36 个 F64 hex dyadic。完整输入读取与 capsule 字节哈希涉及第六段字节；不会把“未作数值解释”写成“完全没有读它的字节”。本实现没有 NPY/NPZ parser。

## 固定问题与单次调用

K=[H_protect;H_teacher]^T，128×44，保护列在前。P 和 Y 是绝对权重的精确 F32 实数值。D 是原 36 个 F64 hex 字符串的精确 dyadic；B=P K+[0_(3×32),D^T] 完全以 Fraction 计算，不能先用浮点乘法再提升。

仅一次 audit_affine_lift(K,P,B,Y,binding,dual=None,stored_f32=raw_rows,trace=trace)。stored_f32 是 rows 原 1536 B，既不是 Y−P，也不是新 cast。原 core 再解码这 384 个 F32 是其未改 API 的有意重复，独立计费。进入核心前拒绝是 0 次；尝试后失败不自动重试。

物理分块事前固定 [0,32)、[32,64)、[64,96)、[96,128)，一个进程串行执行，完整汇总 Gram 的所有 cross-constraint 项。共同对偶来自同一次消元。无网络 worker、异步或分布式速度结论。

所得最优只属于固定有限 K、固定 D、J(X)=||X−P||_F²/2 的精确实数问题。D 的“精确”不表示其先前 log/exp 计算的实数精确性。本次不重新求真正 softmax 目标、不部署新权重、不重测留出、不把既有新32保护失败改成通过，不识别未知历史权重。

## 文件与构建入口

- source/affine_actual_spec.py：固定输入、分块、原核心身份和预算。
- source/affine_actual_inputs.py：跨字段 lineage、精确解码、B 与 canonical problem digest。
- source/affine_actual_run.py：源码/输入准入、唯一核心调用、只读 guard、完整或 partial trace/witness。
- affine_colab_operator.py.in：正常 CPU600 入口、原 cleanup、owned wait4、bounded artifact 保存。
- build_affine_colab_bundle.py：仅字节打包、JSON metadata 与 SHA。它不导入 experiment 模块，不解码 capsule、不构造 Fraction。
- EXECUTION_PROTOCOL.json、OPERATION_BOUND_ZH.md：固定范围与静态上界。

根线程审最终 SOURCE_REVIEW_MANIFEST_V1.json 后，可静态构建：

~~~text
python -I -B build_affine_colab_bundle.py --root <本目录> --input <原AFFINE_INPUT> --review-sha256 <review_manifest的SHA256> --out <全新输出目录>
~~~

输出父目录须已存在。该命令尚未执行。产物是 ACTUAL_FREEZE.json、SOURCE_BUNDLE.zip、NORMAL_COLAB_ENTRY.py、NORMAL_REQUEST_DRAFT.private.json、BUILD_RECEIPT.json；create-only，来源前后及生成文件读回一致。generated entry SHA、压缩大小与最终 request 不能提前伪造。

builder 强制最终源码 ≤262144 B、压缩包 ≤196608 B、解压总量 ≤1 MiB。全部 Python 都在 source cap 内，不以数据输入隐藏执行代码。固定 JSON 也在该源码包内。

## 资源与失败语义

正常 Colab CPU profile 固定 public-ml-600s-work1g-art32m-v1，contract ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc；外层 600 s、work1 GiB、artifact32 MiB。本实验把两个导出文件之和进一步限制为 16 MiB。

child CPU soft/hard 450/460 s、AS≤512 MiB、单 CPU affinity、nice≥15、wall polling480 s、cleanup≤5 s；有475 s协作式 timer。继承限制可能更紧，必须记录。source 解包、hash、归档和最终序列化仍靠正常600 s总界；45 s仅为入 child 前的阶段准入，不是整个 wrapper 硬截止。

保留 wait4 的 exit/CPU/RSS；不再把 RUSAGE_CHILDREN 盲加一遍。Popen 尝试但无返回 handle、或未取得 wait4 终态时，执行/成本为 UNKNOWN，不记零、不换 key 重试。若硬杀造成 RAM trace 未落盘，明确 partial 工作可能未知；CALL_INTENT 仅是调用前意向。

数学上已验证的 UNREACHABLE_EXACT_CONSTRAINTS 会保留左零空间 witness，标为固定等式不可达；它不是可行最优成功。任何身份、Work、bit、时间、内存或输出限额失败都保留，不扩 cap。

## 产物与成本

正常 plan 必须按既有 artifact 接口明确声明：

1. pft971240_exact_affine_real_v1/AFFINE_RESULTS_ARCHIVE.zip。
2. pft971240_exact_affine_real_v1/OPERATOR_RESULT.json。

其他本次自建 work 副本保留诊断，不能把其磁盘用量算零。ZIP 包含 prepared/input/freeze、实际日志、CALL_INTENT、AFFINE_TRACE、AFFINE_SUMMARY 与完整或 .partial witness，逐成员 bytes/SHA。完整 witness 保留理想权重、修复、Y 的逐项残差、共同对偶及原 core scope；不擅改 native/cast/provenance 的 false 标志。

witness13 MiB、trace256 KiB、summary512 KiB、intent32 KiB、每日志64 KiB、operator256 KiB；整个导出含 source/input、ZIP overhead 预留合计≤16 MiB。若巨大分数导致 witness 超限，保留 partial 与真实尝试/成本，不说交付完整。

准备 B 的33828个 Fraction二元操作、6400 F32/36 dyadic解码与原 core Work 分列。core 正常成功路径静态上界910648<1500000，仅是显式 Work 次数，不保证实际 bit/time/RSS/产物入界。parent和child分别计量；上传、正常调度/收取、provider费用、最终序列化之后成本不是已测零。cloud_stopped/released仅由正常 execute/collect 权威回执给出。
