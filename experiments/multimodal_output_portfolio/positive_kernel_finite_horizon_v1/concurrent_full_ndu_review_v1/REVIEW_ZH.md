# 并发 b46f69e 固定范围独立审阅

## 结论

本次只读审阅固定在 `b4fb7e2f41dad512a4c87a6e1333cd2a8f449cbc` 到 `b46f69e733a703bcb02e0c0cab28f0ed50db7bf2`：8 个提交、36 个新增文件。36 个 Git blob 已完整读取，并分别核对 Git blob SHA-1、长度和 SHA-256。没有追读其后并发 head，没有 checkout、index/ref 写入、H、候选导入、单元测试或科学执行。

**可以保留并发历史再并入根本批文件；未发现需要撤销这36文件的确定数学或保存原件阻断。新增跨行费用门是有意义的最小源修补，建议在未来独立向量版本中明确继承。不能将它改写回已冻结 MF9418 的源码，不能将两次纯资格记成同一次，也不能把纯133检查当作该向量费用门或全模型反向已实际资格。**

## 1. 源码身份与实际修补

|项目|根原冻结包|并发包|
|---|---|---|
|13源 manifest|2,299 B / `9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113`|2,277 B / `69c598a56272066c790f74b234f907730cf947507e7eafc674827a33aa643143`|
|mm4_live_reverse.py|23,799 B / `0d9e83b274b18acc8d005d4dffb9bca4b07248d1b1cd400c60efb956b8d1a3ad`|24,208 B / `9f2d809d290b27c56aeee257cffdec89caa6c277f3fb63988273a65d0826f625`|
|其余12源|逐字同一|逐字同一|
|PROTOCOL|3,793 B / `de3399b47ed66a26c76f4e4bd0df67d4797792fa703a3f3b5e5437da77cb0498`|逐字同一|

完整 diff 在 `diffs/source__mm4_live_reverse.py.patch`。只改 `forward` 的准入次序：先检查固定两行形状，调用两份实际 `objective.fee_identity`，再核 `resource_policy_sha256` 与 `old_fee_record_sha256` 跨行相同；随后才进入 native/base/owner 准入和逐行终端请求。循环内复用已取得的各行 fee identity。它没有要求两行 realized fee 数值相同。

独立读取的原 `modal_finite_objective.py` 是 11,530 B / `a096270455fcc76bf3c129ea142dd29d24467883d26085dca9746b952381e8f9`，与原 SOURCE_PINS 一致。其 `fee_identity` 第21–44行要求全部16 static、4 terminal、4 current、dynamic_root/critic 的 Fraction 与两个64位身份；`aggregate` 第138–149行原本就要求同一资源价格规则与旧费用记录。因此新增门与既有全局 objective 合同一致，不会把不同 visible_count 导致的合法逐行费用强制相等。

这个门证明的是已提供合同的完整性与两个身份一致，**不单凭 SHA 字符串证明费用确由原价格规则计算**。实际 profile 仍须从绑定原价格/observations 重算并核逐行费用。也不能把“进入 native.admit 之前”扩大成“外部调用方绝未创建 native 进程”；此函数不拥有创建该 session 的时序。

已全文读13源，包括原严格依赖、pure harness、finite DAG、terminal/encoder ports、live反向与训练端口。原 live 接线的18个声明终端、8新LINEARIZE/8新VJP、两行共享参数、各行一次root readout/initial/input及结构性旧actor/driver零块范围没有被此补丁改变。全向量依赖、外层durable retain、硬终端真梯度和foundation backward仍是后续独立合同。

## 2. Manifest 与新增测试的真实范围

并发 manifest 的13个成员均与 Git 正文、成功归档的 SOURCE_ORIGINALS、SOURCE_BEFORE/AFTER 逐字相等。它将原 `count` 改为 `source_count`，删除 `pure_entry`、`pure_child`、`source_bytes` 和 `vector_entries_not_imported_by_pure`，另加 origin/protocol pin。实际 `run_once.source_inventory` 只消费 members，因此这次 pure runner 没有字段 ABI 阻断；未来按旧 metadata 字段消费的工具不能不经修订直接换 manifest。

新增 `tests/test_fee_policy_admission.py` 是3,271 B / `455d1ce443f44ca3135ee45c20d0c50d6a95e24efee9d8b526b1ad26cb7a1f8d`。静读覆盖4项：两种跨行身份各自不同时拒绝；同规则不同实际费用允许到达 native sentinel；第二行 fee 验证失败先拒绝。它 AST 提取真实 forward，但用 per-row fee validator test double 和 native sentinel，仅核前缀顺序；不是完整原 fee validator、terminal 或向量执行。

README 声称这4测已经通过。**本次36文件和两个并发归档中没有这4测的独立 request/stdout/stderr/returncode 原件，测试也不在13源 manifest 内。** 因此本审只接受其源码覆盖意图，不将 README 的执行声明升级为已独立核验的实际结果；本审没有补跑测试。两个实际133矩阵均明确禁止导入 `mm4_live_reverse`，不能替代该4测的执行证据。

## 3. 三次历史必须分列

|历史|源身份|实际结果|完整原归档|
|---|---|---|---|
|根此前唯一纯运行|MF9418…，`/dev/shm/ndu_full_ndu_pullback_29c21622_v1`|exit0；supervisor wall17.299336526s；133检查；89请求/80返回/9预期拒绝|2,955,183 B / `634431c9a4a5bd48213db6bdae48a8cdee2e835ecc552d41fae798283867aa31`，2,619成员|
|并发 workspace 尝试|MF69c598…，原 `/workspace/scratch/93254713cb3c/...`|固定磁盘门失败：62,840,832 B 可用，小于536,870,912 B；无 child START/科学返回|3,301 B / `ff6656bd0ab41e3c2bda93cc5a9464640cf07bcb137dd4af8958ca65d0b7c644`，4成员|
|并发 pure_actual_v2|MF69c598…，`/dev/shm/hepta_ndu_9325_pure_v2`|exit0；supervisor wall13.914921282s；133检查；89请求/80返回/9预期拒绝|2,955,382 B / `faf2f4036012a49b45cb799a3fcd4ef6ca4d80370c6a9b1b73dc552759b984ca`，2,619成员|

并发成功内部 RESULT 的 work wall 是13.760002109s，根原 RESULT 是17.190825060s；它们与各自 supervisor wall 分层，不混用。并发 child user13.205240s + system0.341646s，RSS20,692KiB；根原 child user16.318191s + system0.352143s，RSS20,732KiB。资源是原 per-process 限额，不能凭 wall 比例归因性能差或更换硬件。

`actual_attempt_number=1` 是每个新执行根的本地编号。全历史有上述两次成功子进程及一次并发0child准入失败，不能据各自字段把总历史写成一次。并发目录根的 `ACTUAL_RECEIPT.json` 明确 FAILED；必须使用 `pure_actual_v2/ACTUAL_RECEIPT.json` 才是其成功来源。

原 sender/执行授权正文未在这些36件中提供，本审不推测提交作者或启动授权归属；根与原作者均说未参与这8个提交。可认定的是固定 Git 对象和原请求/状态/返回的内部证据一致。

## 4. 实际只读核验

`audit_saved_archives.py` 只使用标准库读取既存字节，没有 import 或调用任何候选。21,571项元数据/字节/索引检查通过：

- 并发失败4成员、并发成功2,619成员、根原成功2,619成员，逐成员全SHA、CRC、长度、EOF、唯一安全名称及完整清单核对；另核整档SHA与无尾随数据EOCD。
- 两份成功各13源完整字、manifest/protocol pins、SOURCE_BEFORE/AFTER、REQUEST/START argv、STATUS和完整498B stdout/0B stderr匹配。
- 各2,595项返回索引完整匹配，2,592个record连续无缺，所有记录完整JSON读取；完整LABEL_COUNTS与实际记录重计相等。
- 各89请求ID连续，80完整返回、9实际预期异常的原件与索引全部绑定；各10语义组完成；133保存检查全true。内层计数与protocol及已保存比较门一致：59 C0 forward、69 point returns、9 C0 PB、37 CE forward、13 CE PB、5 control PB、11 graph forward、3 graph PB、26,496次二分、27,048次多项式调用。
- 两次成功的2,592个科学record、CALLS.json及LABEL_COUNTS.json全部逐字相同。RESULT只wall_seconds不同；10个归档成员不同，详列于SAVED_ARCHIVE_REVIEW。身份/请求/状态不同，**相同科学字并不使两个执行成为同一次**。

本次不重算exp/log/C0/FD，也不重新枚举矩阵。逐字相同的原返回可继承根此前已完成的数学返回审阅，新增读取没有替换旧实际资格。两次都明确0 vector/native/encoder/codec/target，whole_model_gradient_qualified=false。

## 5. 文档版本与 canonical 建议

并发 `THEORY_ZH.md` 为19,641 B / `11e5587a9832099658522d3b0dd5daf962d79b3a6f67f3f9cc1a999fc7aebbf7`，恰等于根包已有的 earlier draft snapshot；相较根最终21,390 B稿，少了三个已补充段落：192位组合区间向外舍入说明、同Q控制链的温度4/8与非收缩反例、11块training port和34块保全边界。代码中这些内容仍存在。并发README已解释source-only历史文字，但不能用较短draft覆盖最终数学说明。

建议在新顶层索引（本包 `CANONICAL_INDEX.proposed.json`）显式分层，不移动/覆盖两个immutable来源：

1. 根原 `positive_kernel_finite_horizon_v1/full_ndu_pullback_v1` 继续作为MF9418源码、完整SOURCE_PINS/VECTOR_DEPENDENCY、最终理论及根原实际的规范入口；根本批231路径与这36并发路径交集为0。
2. `full_ndu_pullback_20261227` 保留为并发源修补/独立重定位资格分支，绑定MF69c598与自身两种结果，不复用根原actual身份。
3. 未来向量合并修订若采用跨行fee门，应在新的source revision中明确继承该409B delta，同时保留最终理论、完整依赖/执行准入与独立4测证据边界。当前两份已冻结源码都不静默打补丁。
4. 不追加重复pure科学以解决目录重复；现有纯原件足够分辨两次成功与失败。后续向量资格另行授权，不能从本审或133矩阵推得。

本交付是固定 b46 范围审阅，不声称已审根后来报告的 `9bb4aecb...`。全部新增审阅文件位于独立本机目录，原源、原实际、Git对象未更改。
