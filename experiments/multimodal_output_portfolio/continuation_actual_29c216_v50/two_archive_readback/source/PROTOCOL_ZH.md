# Strict R4 与 GC R2 两份已完成归档的独立全字节读回

## 本包状态与执行入口

本包只有源码、真实原件绑定和 AST/compile-only 元数据。作者未调用读取器、数学函数、模型、codec、采样器、H 服务或 Git ref；没有本轮 actual PASS。根审核后只需向现有 `h_process_start` 原样提交 `NORMAL_REQUEST.json` 一次；当前工具字段为 `stdin`，不是 `stdin_text`。不需要安装、pip、重编后端或重新运行旧作业。

正式入口使用 desktop `/usr/bin/python3 -I -B -S -u -`；stdin 为原字 `ROOT_BOOTSTRAP.py`。bootstrap 核完整 reader 与完整绑定的 bytes/SHA，再执行同一 reader；两份原 actual normal 的 request/start/status/logs 均原字 base64 携带。新任务只读取下列已知保存路径，所有输出写独立 create-only 根：

`/home/qian-qi/HeptaRuntimeTasks/ndu-strict-r4-gc-r2-archive-readback-29c21622-v1`

唯一 key：`ndu-strict-r4-gc-r2-archive-readback-29c21622-v1-first`。本包不自行启动它，也不声称该 key 已有执行。

## 已确认的实际布局

**两个生产者都没有 `run/` 中间层。** 本结论由各自冻结 `Files` 构造和 `put/json/archive` 全文确定，不能由先前失败的多文件读取推断。

| 项目 | Strict R4 | GC R2 |
| --- | --- | --- |
| 实际作业 | `1a2becfefbf-49c7-d9e2` | `1a2bed6f58b-49c7-dad8` |
| 输出根 | `/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-Q192-readback-29c21622-v4/first_saved_v4` | `/home/qian-qi/HeptaRuntimeTasks/ndu-sampler-retained-gc-three-routes-29c21622-v2/first_three_routes_v2` |
| 源根 | 同任务根的 `source_package` | 同任务根的 `source_package` |
| whole ZIP bytes | 20852753 | 24831873 |
| whole ZIP SHA256 | `a4731622a746e505e2f877d27d50fb6ae1f1638a208be918f08c6f67e08d9dd5` | `ee9afa955121c39e9f2f88aba7a30eed82aba02bda8555a13cd0658f59cde766` |
| ZIP 成员 | 24 | 991 |
| manifest SHA256 | `e882570eda2fc29c124bf0b97661d36b25bc2e55f1c8505ef07a4c343b9bcd50` | `c04012bfc3c0acff379dd121ca83c32acc82233936e914ec78625418efe44f72` |
| 源 payload 数 | 111 | 79 |
| 原件 basename | `RECEIPT.json`, `RESULT.json`, `PROCESS.json`, `REQUEST.json`, `SOURCE_BEFORE.json`, `SOURCE_AFTER.json`, `FILE_MANIFEST.json` | 同左；另有 `ENVIRONMENT_BEFORE.json`, `ENVIRONMENT_AFTER.json`, `TYPED_INDEX.json`, `SAMPLER_INDEX.json` |

所有表中 basename 直接接相应输出根。`ORIGINALS.zip` 也直接在根下。两个 `RECEIPT.json` 都在 archive 完成后写出，因此不属于 24/991 成员。

Strict 的 `sr_io.Files.root` 就是命令 `--output`；`json` 写 canonical JSON 加一个 LF，终态 stdout 第二行就是完整收据原字。GC `RouteFiles` 继承 `rm_io.Files`，root 也直接是 `--output`；其 `json` 写 canonical JSON 不带 LF，stdout 的 `print` 另加一个 LF。reader 分别精确比较，不重排、补造或删除日志。首行是 root 原 preexec CPU placement，分别为 CPU16/CPU22。

## 完整读回范围

1. 八个实际 normal 原封套先按冻结 bytes/SHA 保留，解包后核同 job、原 request 对 START 的 host/executable/argv/cwd/key/env_keys、真实 launched/reused=false、success0/not-timeout/not-cancelled、完整 durable 两流的 offset/size/EOF/seen/stored/synced/truncation。stdout 原 receipt 与独立 receipt 原字按已声明序列化边界连接。
2. 两份 whole ZIP 均全读到实际 EOF、固定长度和 SHA。打开同一已哈希字节；核单盘 EOCD/无尾缀、成员数/唯一安全路径/regular mode/ZIP_STORED/无加密、每个 local header 与 central directory 的长度和 CRC、连续完整 member extents。
3. **每个 ZIP 成员**流式读到 EOF/CRC，逐块与同输出根下同名 standalone 原文件比较。原文件 no-follow、single-link、before/after descriptor/path 一致，记录 SHA、bytes、CRC 和完整稳定 token。整个两档完成后再核所有已消费版本未变。
4. 实际 `FILE_MANIFEST.json` 必须覆盖每个且仅每个其它成员。Strict 保留 `unacknowledged_prefix_files=[]`；GC 保留其继承的 `ndu.ten-R.metadata-files.v4` 字符串，不伪改为新名字。
5. 两个完整已安装 source manifest 是原 normal 的固定 MF。逐一读取 190 个 payload 和两个 manifest 全字；完整遍历 source namespace，不允许多/少/非regular/symlink。实际 archive 的 SOURCE_BEFORE/SOURCE_AFTER 原字相同，完整 map 与当前全字闭包相同。只是来源审计，不 import 任何候选。
6. REQUEST 与原 normal 参数、原完整 INPUT/BINDING 同点相连。实际 RESULT/PROCESS/RECEIPT 保留原字并核成功、error/null、收尾错误空、work 未过期。
7. Strict 遍历全部保存的 `checks/RELATIONS.jsonl`，核 sequence、passed、计数与 RESULT。核 136 保存数学记录、156 selected graphs 只是该实际 reader 的保存声明；六个区间原字投影，不重算。其内嵌旧 joint82 archive 的全部 **bytes** 被此次作为外层 member 核验，不再次遍历旧 1024 个成员或运行早期数学。
8. GC 核原 100 typed 和 608 sampler 索引/ACK/sequence/完整 bytes、全部注册 CAS 与每个 node 的 data 引用、12 payload 及三条实际 emit ACK、固定计数完整字典。检查原图 metadata；不构造 NumPy/Fraction/codec 类、不重新验证全部对象别名或重新做 CDF/exp/log。保留原 producer 的每返回比对声明，与新独立数学证明区分。

这是新增的**保存证据完整性与元数据关系检查**。不会把已有 producer PASS 自动复制成本轮 PASS，不声称新的质量、性能、全域概率、原始 IEEE 梯度或全模型验证。任何缺件、不同原字、失败 normal、EOF 不完整、计数不合、封口错误均失败。

## 有限资源、输出与失败语义

- normal 240 s / 768 MiB / 100% CPU / nice15；内部 AS512 MiB；CPU120/150 s；主读回180 s，closing最多30 s，绝对上界210 s。
- work 到期锁存永久 expired，进入同一绝对 closing 截止；closing 截止及最终退出均 `os._exit`，没有取消 timer 后解释器收尾窗口。没有重试或预算延长。
- 每个原 ZIP/单成员/展开总量不超过32 MiB；当前固定 whole bytes 本身更窄。源每件4 MiB、各包总8 MiB、遍历512项；原 JSON metadata8 MiB；累计实际读取384 MiB。自身证据≤12 MiB、≤192文件、证据 ZIP≤16 MiB。
- 顺序处理两个档，既存大 ZIP 不复制进新证据包。每个完整 ordered member index 采用严格≤65536 B的 JSON 批次，包含 original sequence/name/bytes/SHA/CRC/standalone path/token；全 source map 索引同样分页。两个 SUMMARY 和总 RESULT 都≤65536 B。
- 新输出保留 reader/绑定、8 normal 原字、解出的两流、两receipt/result/process、source前后/manifest、真实 input、索引批次、SUMMARY、RESULT、FILE_MANIFEST、`READBACK.original.zip` 和其后的 `RECEIPT.json`。
- `RESULT.passed_before_evidence_archive` 是最后自归档前状态。最终接受必须核外层正常返回、末 receipt.passed、完整自归档以及 closing_errors，不能只看中途 RESULT。失败时先保存真实异常，再在剩余关闭预算内保全已 ACK 元数据；未完成写入留原路径但不伪称已被归档 ACK。到硬截止只保证此前已 fsync 的前缀，可能没有最终receipt。所有失败非零，不预填PASS。
- 本轮 parent 要求的真实 full archive 原件在 desktop 就地消费；不是已下载到本聊天文件系统的声明。

## 作者静态验证

仅全字读取两个冻结本地源码清单（111＋79 payload）、上述调用链和已保存 normal 原件；读取器及 bootstrap 只 AST/compile，**0函数执行**。所需 actual whole archive、独立 RESULT/PROCESS、receipt 在执行时才读，未知 actual 输出均未填成成功。`metadata/STATIC_SOURCE_CHECK.json` 明确保留本轮 actual 为空。
