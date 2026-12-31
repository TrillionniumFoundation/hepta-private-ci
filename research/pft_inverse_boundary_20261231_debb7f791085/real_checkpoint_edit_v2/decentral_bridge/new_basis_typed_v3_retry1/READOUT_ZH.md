# 修复后新基的两条 Typed 闭环 v3

## 这次实际闭合了什么

两父版本各一条 **新保护基 → 存储 FP64 投影数据 → 原始数据身份 → 精确 normal statistic → source-Gram decode 验证 → canonical 字节往返 → 单块聚合** 已真实完成，状态为 COMPLETED_NEW_BASIS_TWO_TYPED_RECORDS，exit 0。

本次使用数值修复模块 protected_reduction_v2.py（b8b0a350…），不是旧基下的两条原记录。此前独立静态审阅指出“新数值基与旧 Typed 记录不能拼成同一条执行链”；这个缺口现在由两条新记录的实际执行部分闭合。完整 q224 多块求解、严格 margin/F32 模型接受、物理分布式和独立 holdout 仍未覆盖。

聚合结果见 [actual_run/RESULT.json](actual_run/RESULT.json)，冻结入口见 [check_new_basis_records.py](check_new_basis_records.py)，数据/数学/资源合同见 [PROTOCOL.json](PROTOCOL.json)，源身份见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

## 同一问题与新基身份

本轮继续读取原两父真实 98-forward 特征快照，没有再次加载模型或运行 forward。原 terminal、三份 NPZ 的 bytes/SHA、两父绑定、原 4/6 tensor mask、32/16/1 分组和训练标签来源都按原 input_contract 核验；保护与开发标签保持缺失。

每父 H 为 768×224、K 为 768×112。目标仍由已存实际 FP32 logits 转成 FP64，只抬高训练真类至 max(原值, 最大竞争类+0.01)，再减去理想 FP64 base+B@A 父行含 bias 的 logits。每项权重仍为存储 FP64 float(1/224)，不按本地行数归一化，physical_prior 为零，原软 L2 regularizer 为 1。

重建修复后的保护基时，rank_atol=rank_rtol=1e-12 不变，保留 q=224 和保护秩 112；保留 U 两次重投影后 thin QR，不删方向。H/K/r/weights/prior 五组 source identity 与已经完成的 numeric v2 完全相同；本轮不重复完整零空间求解。

为这个接口探测预声明的两个基诊断门均为 1e-12：max abs(KᵀB) 和 max abs(QKᵀB)。它们只是有限精度投影准入，不是模型接受门。

| 新基指标 | configured_parent | latest_retained |
|---|---:|---:|
| q / rankK | 224 / 112 | 224 / 112 |
| max abs(KᵀB) | 2.0650148258027912e-14 | 3.019806626980426e-14 |
| max abs(QKᵀB) | 1.6653345369377348e-16 | 1.48318857196017e-16 |
| 与前次数值 v2 的 KᵀB 诊断逐值相同 | 是 | 是 |
| 完整新 B 的数组 identity | 135e74be84f8148eb34cdff82ce8a06a7a64a1b9595cd49b55097e8173e6a54f | f8f016ca68a77ca9b4d63f513c6ac2704d2ec827833d89e25ab4f7aed83979d9 |

这些保护残差是 FP64 观测，不被称为精确实数零。

## 每父只验证一块 28×32 原始数据

每父只取前 28 条观测、前 32 个低维坐标。局部权重总和是 0.12499999999999999，完整权重总和是 0.9999999999999997；每项权重的 F64 hex 仍是 0x1.2492492492492p-8。

每块以原 raw_reference 和 attach_data_stat 构造 source-bound 精确 Fraction 数据和统计量。新生成的 NPZ 先读取为固定 bytes 并计算 SHA，然后由 BytesIO 解析；解析出的 shape、dtype 和数组字节与原计算值逐项相同，再用这些已解码数值进行 exact attachment。这避免了先 hash 文件、再用路径第二次读取 NPZ 的缺口。三份原始 feature NPZ 也由既有 verified_npz 的已哈希 BytesIO 路径解码。

canonical context 绑定父版本、图、H、K、新 B、完整变量 metric、原始观测顺序、全局权重、目标、单位、存储解释、源码和资源合同。局部 context 仅用于这一个数据统计量探测，common prior 为零；完整 q224 的物理 L2 prior 没有被重复加在局部数据中，也没有在此求解。

Source-Gram V2 从 source-bound A、r、非负对角 weights 精确重建 G/g/c；随后 decode、再次 encode 和 aggregate 都重新验证原始来源。两父：

- 各构造一条记录，source verification 完成。
- 重新编码的 canonical stat 与原 stat 逐字节相同。
- 零 prior 单块聚合的 G、g、c 与该 stat 精确相同，common-prior 调用计数为 1。
- 全部仍使用原 MAX_BITS=4096 与原维数、消息、算术、哈希、验证预算；没有用放大位数上限消除错误。
- 没有运行旧 V1 的失败路径来重做已知实验，也没有使用丢失的旧私有块。

## 实际字节、位数和工作预算

| 指标 | configured_parent | latest_retained |
|---|---:|---:|
| 原始 FP64 payload | 7,616 B | 7,616 B |
| NPZ 工件 | 8,396 B | 8,396 B |
| canonical context | 14,275 B | 14,275 B |
| canonical stat | 105,563 B | 105,615 B |
| context+stat / FP64 payload | 15.735031512605042× | 15.74185924369748× |
| 全链最大尝试分子位数 | 158 | 157 |
| 全链最大尝试分母位数 | 182 | 182 |
| Fraction operands/results 观测次数 | 736,564 | 736,564 |

位数峰值覆盖原 attachment、source verification、encode 和 aggregate 全链；Work.rational 观测包装对每次调用仍委托原验证器，未改变任何拒绝条件。原 make_data_stat 仍是本轮最大的单操作：123,466 次算术、878,778 次验证，均在原单操作预算内。

这些 wire 数字仍显示较大开销，不能据此宣称高效网络传输。精确存储值统计量的验证通过，不等于其外部数据因果来源、物理 worker 身份、低延迟网络或全尺寸并行吞吐量已经验证。

## 两次尝试与存储恢复

第一次使用相同冻结 checker，把输出直接写到共享持久盘。进程最终 exit 1，OSError Errno 28 / No space left on device。只有 configured 的 raw NPZ 与 context 完整写出；configured stat、latest NPZ、TRACE 为 0 bytes，RESULT 未写。因此第一次没有可核验的完整 Typed 闭环，不能算一条或两条通过。该失败及部分原件独立保留，见 [FIRST_ATTEMPT_FAILURE.json](FIRST_ATTEMPT_FAILURE.json)。

经 root 明确授权，第二次 **保持 checker、协议、源码 manifest、科学输入、数学门、CPU/AS/线程限制全部不变**，仅把输出改到有空闲容量的 /tmp 新目录。存储恢复控制器预检该文件系统至少 32 MiB 空闲，保留旧失败目录；在同一个 OS 调用返回前，将完整子进程输出、source、controller 和 SHA manifest 压缩归档并回传到独立 V8 存储。因此后续 executor 重置不需要再次计算来找回此次成功结果。

两次 entry source 都是 33205 bytes / 00214599edd3a56a1cd8a4934682d4f019b9cc48587ac05c0370db732ee0540b。source manifest 都是 3227 bytes / 487be3c44b87850e88593fa73112d20fb1b8053a911429ed7a7a5e28da5f0574。成功重试的 configured raw/context 与第一次完整部分工件的 SHA 也逐项相同。

旧 probe 的六份私有块未在 R4 恢复包内，本轮没有为恢复旧物重算旧 projection；本轮新块属于新 B，不能更名冒充旧块。旧完整历史 TRACE 的缺失状态也未改变。

## 成本与真实终态

成功运行的成本记录：

- entry 至 RESULT 构造 wall：9.428661472000385 s。
- entry CPU：7.981312945000001 s。
- process CPU user+system：8.40297 s。
- 完整 child 调用 wall：10.054655964999256 s。
- 峰值 RSS：59,527,168 bytes。
- CPU soft/hard 30/31 s、wall alarm 60 s、AS 2 GiB、单文件 8 MiB、一个 CPU affinity、数值库一线程。
- Python 3.12.16、NumPy 2.3.5、threadpoolctl 3.6.0。

entry 成本不含最终写文件和 controller 压缩/传输。首次失败另有工具观测 wall 5.859281933 s；其 CPU 与完整 stage 成本因终态写入失败而不可恢复，不补造数值，不把它从总工作历史删除。

本轮全部为 0：新模型加载、forward、训练步、Torch import、物理分布式工作者、完整零空间重解、严格 margin 接受、模型部署接受。原 98 forwards 只是既有特征来源。

## 核心工件身份与后续边界

| 工件 | bytes | SHA256 |
|---|---:|---|
| actual_run/RESULT.json | 19447 | c0790564201a93329fe2f0c9094452dcc18fd9c8282ed8611df54d92ac6f676f |
| 私有 TRACE.private.json | 25779 | ef97871b146813508e27465e49cbaa9df6a914d8554c9b761c836944ddf9655e |
| 私有 complete_attempt.private.zip | 90226 | 5bc5ee5b42d3262971d181a615cd07094f34eac90421da0c8b874b41abd5ac60 |

公开白名单仅含 source、协议、源码身份、聚合 RESULT、失败摘要和报告。私有 NPZ、context、stat、TRACE 与 archive 不进入公共 Git。

这里完成的是两条新基小块接口链。下一步可直接复用这两块做来源绑定不变的整数/dyadic 精确 Gram 对照；若改算法，需保留 canonical 结果与 4096-bit/work 门逐项一致。完整 q224 多块组合仍需自己的准入、非零物理 prior 来源证明、求解和 F32 模型接受路径，不能由这两条记录外推。

