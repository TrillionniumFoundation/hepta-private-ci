# 已验证记录 wrapper 的最小资格协议 V1

## 执行前状态

新源码尚未运行；计划仅一次有限合成资格，不读取真实 NPZ、旧实际 private messages 或模型，不重跑既有 affine/codec/wire 资格套件。根代理全文审阅并接受 source freeze 后，才可执行。本文件的 12 项是预期检查范围，不是已通过计数。

原四核 SHA、原 cleanup helper SHA 和全部新依赖由 SOURCE_REVIEW_MANIFEST_V1.json 逐文件绑定。运行入口是 qualify_verified_handles_v1.py，必须提供 --freeze 与新的 --out；输出存在即拒绝，不覆盖、不重试。测试本身只使用固定的小 Context：1 列、[0,1] 域、有理常数线、最多 4 个批次。各用例可以创建独立 Arena，Arena 硬上限只能降低。

## 十二项新语义检查

1. 同 Addition、同 Removal、撤销后既有同 payload 再发：返回完全相同父句柄；原数学调用、历史复制与完整 State 编码均为零；结果与原 strict 成功结果一致。
2. tombstone 先到、首次 Addition 后到：保留完整 Addition 历史而保持不可见；已撤销 tag 的不同 payload 仍冲突，根不变。
3. 完整 payload intern：相同 bytes 复用记录；origin/raw_sha 不同不得合并；相同 tag 的不同 payload 可在独立分支存在。
4. 外部完整 State 导入：所有保留批次归入相同 intern；已导入索引能识别重复；被污染 visible 由原完整 gate 拒绝。
5. exact typed identity：跨 Arena、原始值、同 owner/slot 的未注册伪造对象、bool slot、不可复制句柄及关闭后引用均拒绝。
6. Addition slot 容量：单消息与晚期多 payload State 导入拒绝均原子；临时已处理工作保留，已提交注册表不变。
7. State slot、payload 总字节、State 累计字节容量：实际旧 assemble 完成后再拒绝时，也不发布新根。
8. 单次 wrapper 工作上限 20：前三次新增批次可建立，第四次在已完成 assemble 后工作预算拒绝；部分工作不丢、根不变。
9. 原 Context permanent addition history gate 保留；新的 wrapper 不越过旧语义上限。
10. whole-batch 撤销恢复隐藏线；不同顺序的规范 State bytes 相等但句柄无需相同；导出成本与原父状态不变均检查。
11. Context、来源、实际 Arena 容量绑定、raw bytes、非约分 Fraction 和非空 trace gate；拒绝不能变更原状态/调用者 trace。
12. 两次真实小 CLI：一次正常重发/导出、一次绑定错配拒绝。正常输出与原严格状态的规范 bytes 精确比较；两次子进程终态都必须已知。

fixture 使用原 prepare_batch/empty/apply 生成明确的合成参考，单独保留这些旧内核调用的 traces；它不是重新运行旧资格套件。每个新 API 尝试/完成、预期拒绝、fixture 调用、实际 CLI 子进程均独立记录，不把 12 项等同于 12 次 API 调用。

## 有限进程与失败记录

只启动一个资格主子进程，固定 1 个可用 CPU，RLIMIT_AS=512 MiB、RLIMIT_CPU=(30,31) 秒、RLIMIT_FSIZE=16 MiB/文件、core dump=0。主监控墙钟 60 秒，随后最多 5 秒 cleanup；这些是预算，不是计划占满的运行时长。两次 CLI 继承主进程的 CPU affinity/资源限制且不建立新进程组，每次等待最多 5 秒，必要时 kill 后最多 2 秒 reap。CLI 源码不产生后代。

复用已资格化且逐字相同的 wire_process_cleanup_v2.py（SHA 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2），不重跑旧 6 项 cleanup 资格。正常等待循环接收终态与 finally cleanup 的终态分别记录；异常后才 reap 到 exit 0 也不转成科学成功。

未知主进程或任一嵌套 CLI 终态时，完整 child-tree CPU/RSS 为 null；已收割观察量另列。所有 source 前/后、freeze、结果 parse 和库存错误保留在 errors，不能因验证错误丢失运行记录。receipt 写入失败时 stdout 留完整 receipt，不自动启动第二次。

通过门包括：12/12 用例、2 个 CLI 已知终态、实际资源限制匹配、固定 source/freeze 前后相同、无验证错误、正常主等待终态 exit 0。只读 source hashing/JSON/打包属于实际工作，但不是模型 forward。未知 I/O 物理字节量不填零测量。

## 输出与限定

输出 CASE_TRACE.jsonl、CONTROLS.json、STDOUT/STDERR、两个 CLI 的合成输入/输出/错误，以及 OPERATOR_RECEIPT.json。逐项和完整子进程 CPU/wall/RSS 都记录；计数不是大整数单位时间或机器指令总数。

新 wrapper 的数学工作仍来自原 exact kernel。通过这些有限控制只能资格化本次新的记录/转移/边界接线，不证明敌对 Python 内存安全、所有硬件行为、所有预算顺序成功或真实去中心化网络收益。当前 actual/model/NPZ/candidate/optimizer 数量均为 0；任何以后实例都需要单独输入绑定和费用记录。
