# 存储偏差：完整来源绑定与只读执行接口

## 1. 当前成果与声明范围

核心 storage_gap.py 与数组层 bound_storage_gap.py 保持各自已审阅的原字节。新增文件层从四份已存在的归档读取数组，精确计算给定 stored-u 点的理想固定系数更新与实际 F32 十字段更新之间的距离。它不生成新候选，不运行参数 apply、packet decoder、优化器、模型前向、SVD 或 inverse GELU。

核心数学与 dyadic 算法见 THEORY_ZH.md。本包不把固定 F64 系数族的全域最小界改称 F32 存储候选的全局最优，更不推断整个大模型的最优权重。存储偏差是同一点、同一 parent、同一固定系数下的精确比较。

执行源码为 storage_gap.py、bound_storage_gap.py、file_storage_gap.py、storage_gap_runtime.py、run_storage_gap_audit.py、run_storage_gap_operator.py。前两层已分别通过12项与8项作者控制。文件层和执行封装终版通过23项控制；其独立核心逐位 oracle 由另一审阅者执行，身份另列于来源清单。

## 2. 数组接口

```python
bind_and_audit(groups, binding, trace={})
```

| groups 成员 | 必需数组 |
| --- | --- |
| coefficients | a0、a1、v、w |
| analytic | C、D |
| original_fields | base_w1、base_b1、a1、b1、base_w3、base_b3、a3、b3、base_ln_weight、base_ln_bias |
| final_fields | 同样十字段 |
| candidate_aux | u、selected_rows |

u 是 shape=(1,) 的 F64 数组；C/D 与固定系数是 F64；十字段必须为固定物理布局的 F32。little-endian、原生 IEEE binary64 是明确硬门。形状上限为 feature≤768、constraints≤43；行索引严格递增且唯一。

binding 的精确键为 schema、parent_id、groups、u_binary64_bits_hex、proxy_energy。schema 为 hepta.storage-gap.bound-arrays.v1。每个数组的记录恰为 shape、dtype=str(dtype)、sha256(C序字节)。parent_id 为原十字段身份表的 sort_keys=True、separators=(',',':')、ASCII JSON 的 SHA256。

u_binary64_bits_hex 是64位无符号位模式的16位小写hex，不带0x。proxy_energy 使用同一存储 u 的 binary64_u_exact_proxy_energy，包含约分后的 numerator_hex 与 denominator_hex；可保留原报告的两个 decimal 显示字段。不能用未舍入 chosen-u 的目标值替代。

数组层前后各核28个数组，共56次数组身份核验；另核其他八字段逐位不变、核心源码前后身份，并调用核心一次。在其余八字段保持后，两块 stored_update_sq 的和可解释为本次十字段集合的实际更新平方范数。它不自动等同整个 LLM 的全部参数范数。

## 3. 文件接口与四个归档

```python
audit_files(request, trace={})
```

request 的精确键为 schema、parent_source、artifacts、dimensions。schema 为 hepta.storage-gap.file-request.v1；parent_source 为原已冻结源码目录的绝对路径；dimensions 恰为 feature、selected、constraints 三个普通整数。

artifacts 恰有九个角色。每个引用恰为 path、bytes、sha256；path 为绝对路径，bytes 为整数，sha256 为完整小写64hex。符号链接文件、超过128 MiB的单个输入文件、身份改变均拒绝。

| 角色 | 内容及使用方式 |
| --- | --- |
| input | 原始输入 NPZ；完整数组身份来自 input_manifest |
| analytic | 原解析 NPZ；完整数组身份来自 analytic_manifest |
| coefficients | 新 global 候选冻结的六成员系数 NPZ |
| candidate | 唯一新 global 候选的十五成员 NPZ |
| input_manifest | 原 GELU_INPUT_MANIFEST.json |
| analytic_manifest | 原 JOINT_SCALE_CANDIDATE_MANIFEST.json；只读取 JSON，不读旧 candidate NPZ |
| candidate_manifest | 新 GLOBAL_CANDIDATE_MANIFEST.json |
| public_results | 已成功的 GLOBAL_PUBLIC_RESULTS.json |
| strict_results | 指向该新候选的 OPTIMIZED_STRICT_PUBLIC.json |

四归档按 input、analytic、coefficients、candidate 固定顺序处理。每份文件先完整验证大小与 SHA，再从同一份已验证字节通过 allow_pickle=False 解码。ZIP成员上限256、声明解压总量上限256 MiB，禁止重复成员、目录和路径成员；每数组至多768²元素，维数0至3。完整成员集合与全部 shape/dtype/SHA 必须吻合；标量、3D捕获量、q0/q1、left/right、targets 等不参与新数学计算的成员也不能漏验。

成功时仅有四次实际 np.load 调用。归档处理 attempt 不代表已调用 np.load：ledger 另有 np_load_invoked、np_load_returned，以及 members_attempted、members_completed。completed 表示成员解码完成，identity_qualified 才表示完整数组身份通过。哈希或 ZIP 门失败可留下 attempted=true、np_load_invoked=false，不能计成一次已执行的 decoder。

## 4. 原 parent 与数学点的连接

原 JOINT_SCALE_SOURCE_MANIFEST.json 固定 SHA 为 ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d，共26个文件。加载器先核该清单及全部文件，再从已核验的源码字节直接 compile 既有 reference.one_row_construct、column_shift_core、dyadic_norms、joint_scale、joint_scale_core；临时模块表结束后恢复。它不依赖缓存 .pyc，也不使用已有同名模块替代冻结源码。

原十字段只通过既有 joint_scale_core.parameters(data) 恢复，不传入 new_w1/new_w3。该 helper SHA 为5863f3cd889a4b89e00485b52f7471d5522929eec744bb4f820a3b150ae4025c。内部调用 column_shift_core.parameter_arrays，恢复 F32 原始十字段，结果必须逐项匹配新 candidate manifest 的 original_fields，随后验证 parent_id。

原 input manifest、protocol、analytic manifest 与新 public result 的 parent_artifact_sha256 交叉连接；新 candidate/coefficients 文件与其完整数组表、final_fields、source freeze 相互连接。strict 结果必须完成且指向同一份 input/analytic/new candidate/coefficients/manifest/public result。这里只验证已有 strict 结果的来源身份，不重算其概率界。

w 必须逐位等于 analytic.original_selected_head，也必须等于 input.head[selected_rows]。这是对冻结存储 F64 head 映射的验证；本次不从 base/LoRA 再构造完整物理 head，不把既有 F64 head 误称未经舍入的精确实数复合权重。

C/D 和系数分别由原解析清单与新系数清单约束；candidate.u 的 F64 位模式必须与公共 u_binary64 相同；核心重新求出的精确 proxy 平方能量必须等于公共 binary64_u_exact_proxy_energy。其余八字段逐位保持后，所有未选 body/head 坐标仍扫描并计入实际偏差。

## 5. 执行冻结格式

STORAGE_GAP_SOURCE_FREEZE_V1.json 只冻结本批源码、理论及控制记录，本身不授权真实数组读取，也不能直接用作执行 freeze。

实际执行另建 schema=hepta.storage-gap.freeze.v1 的 JSON，至少包含：

```json
{
  "schema": "hepta.storage-gap.freeze.v1",
  "files": [{"path": "相对源码路径", "bytes": 0, "sha256": "完整SHA256"}],
  "request": {"bytes": 0, "sha256": "冻结private request的完整SHA256"},
  "parent_source_manifest_sha256": "ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d",
  "qualification": {"passed": true},
  "profile": {
    "cpus": 1, "threads": 1, "memory_bytes": 536870912,
    "file_bytes": 8388608, "cpu_seconds": 180, "wall_seconds": 180,
    "python": "3.12.16", "numpy": "2.3.5", "scipy": "1.17.0"
  }
}
```

以上是格式说明，含占位值，不能执行。files 须含六个执行模块，也应含对应资格与审阅材料；每个路径安全、唯一、位于源码根目录内。实际 request 由持有真实身份的 root 建立并审阅；本子任务没有打开真实 NPZ。

唯一入口为 run_storage_gap_operator.py 的 --request、--freeze、--freeze-sha256、--out。新 out 必须不存在。operator 前台只派生一个子进程，固定一个 CPU affinity、四个数值线程环境变量为1，RLIMIT_AS=512 MiB、RLIMIT_FSIZE=8 MiB、RLIMIT_CPU=180秒，墙钟180秒；soft/hard限额必须一致。子进程再次验证源码、request、版本与实际资源限制后才触碰归档。

## 6. 失败、资源与 I/O 口径

所有普通 Python 异常保留已开始的文件/成员/原映射/数组核验/核心整数工作 trace；完成数学计算后发生的文件变化仍使总体失败。加载器结尾重新核同一批来源文件，执行层也重新核自己的源码、freeze 与 request。Popen 尝试、确认启动、回收分别记录；启动异常、墙钟超时、KeyboardInterrupt 均不自动重试，已启动的子进程要 kill/reap。

SIGKILL、进程资源硬终止或无法写出结果时，最后进行中的工作量可能未知。operator 明确记录 child_result_available 与 partial_child_work_unknown，不用缺失结果补造零工作。输出公开错误只有类型与阶段，不泄露 private request 路径。

file_read_ledger.python_read_bytes 只是该读取函数实际交给 Python 的字节数，不包括解释器导入、数组哈希、核心源码自检、执行 freeze、文件系统缓存或系统层其他读取。logical_io_bytes 与 physical_io_bytes 继续为 null。数组层 array_bytes_hashed 也不能冒称磁盘或网络 I/O。

operator 的 wall/userCPU/systemCPU/peakRSS 覆盖整个子进程，包括导入、四归档解码、原 parent 映射、精确偏差、前后哈希与序列化。内部各层时间是嵌套范围，不能相加到整进程费用。核验运行费用与既有候选构造/decoder benchmark 费用独立报告。

## 7. 已执行控制的范围

LOADER_OPERATOR_CONTROLS_V2.json 绑定终版源码前后 SHA，23/23通过；整套 wall=1.2499819029999344秒，userCPU=1.026155秒、systemCPU=0.19633499999999998秒、peakRSS=53460 KiB。测试子进程使用1 CPU、1线程、512 MiB、60秒控制上限。这些是合成资格费用，不是实际768维核验费用。

11项文件控制使用 tiny NPZ，包括标量/3D成员、完整四加载手算结果、同名缓存隔离、未改生产 pin 时拒绝 tiny 源清单、原公开26文件源门、公共失败状态、文件改变、额外ZIP成员、head映射失配、proxy失配后的完整整数工作、late mutation、维度与 JSON/size/symlink/trace 门。12项执行控制用 mock 子进程验证冻结、profile、零启动、启动失败、超时、中断、成功结果的四解码要求、晚源码改变与失败 trace。mock CLI 不构成一次真实受限子进程核验。

Tiny end-to-end 文件控制只在测试进程内替换 parent manifest 的摘要与大小以绑定合成清单；冻结核心/既有 mapper 源码未改，生产 pin 未改。另有控制明确验证未替换生产 pin 时 tiny 清单被拒绝。

V1的23项控制与日志保留。V2的唯一实质改动是把归档处理尝试与实际 np.load invocation/return、成员尝试/完成分开，补上相应断言和 operator 成功要求，再做终版资格。没有重跑核心作者资格，也没有任何真实 NPZ 读取、新候选或模型执行。
