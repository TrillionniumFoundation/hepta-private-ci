# Baseline core revision 02：F1/F2 与 trace 的独立差异复核

## 结论和范围

在本次已读固定字节中，F1（先读后拒且遗漏实际返回字节）、F2（close/abort 覆盖首错）及 trace 剩余额度/EOF 计数三个问题已在源码层闭合，未发现新的确定阻断。结论不等于资格或实际模型通过；父端 saved_rows/history/IO 重折叠尚未交付，不纳入本次判断。

候选根为 /home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/core_revision_02；SOURCE_MANIFEST.json 为 2020 B，SHA256 32209ae79b08a9eb35320582554beee5d77e5d1c0f89ed64ebaab0ba14f1d48b。原 v1 源和原独审保持。此次只读全文与字节比较；零 import、AST、资格、模型、梯度、LP、HIA、Native 或 Git 变更。

## F1：预约在读取前，实际返回先入账

source/baseline_io.py 的 Reads.admit/consume/release 与 read/selected 已全文核读。文件先以稳定 stat 的完整 extent 加 1 B 探针预约，NPY 成员先以 ZIP 声明 extent 加 1 B 预约；actual + outstanding + requested 超 cap 时尚未打开该文件或该成员进行内容读取。8 GiB 文件累计和 3 GiB NPY 累计均未增加。

每次 read 请求不大于 ticket 剩余量。返回后先登记 event/ticket/实际累计，再检查真实 extent 或越界，故违规返回也不会从账中消失。正常 EOF 后释放未用探针预约；失败 ticket 也在 finally 中结算。consume 即使遇到大于预约的异常返回，也先保存实际 amount，再锁存拒绝，release 不会重复扣已消耗部分。

require_closed 检查 attempted/admitted/completed 相等、failed/refused/outstanding 为零、actual 等于 returned，以及 reserved = returned + released。保守地因最后 1 B 探针无可预约空间而拒绝，符合原不扩预算的范围。

baseline_blocks.load 仅由旧 bounded_npz.selected 切到此 Reads.selected。对照父 bounded_npz.py，完整 ZIP 成员集合、无重复、普通类型、无加密、压缩种类、声明大小、CRC 读取、原 npy 的 dtype/shape/finite/完整 payload 门保留。这里统计返回到 Python 调用者的字节；不声称覆盖 codec 内部所有临时缓冲字节。

## F2：首错与清理失败分开

close_preserving 捕获并记录清理异常；Reads.read 的 primary 和 event.failure 保留原读取/校验错误。仅 close 失败时仍抛出该错误、标记 complete=false；已有 primary 时不覆盖它。字节预约、文件读取墙钟/CPU 和 cleanup_failure 在 finally 中保留。

NPY stream 与 ZIP archive 分别有主异常和清理异常处理，完整 payload 的已发生计数不会因后续 close 失败消失；失败仍不能通过 require_closed。

baseline_reuse.close_volume 在清理前先从 self.volume 移走 stream，记录一次 close_attempted；首个 EOF/extent 错误不会被 close 替换。abort 先锁存首错、再独立保存清理失败，不再把 gzip.close 异常抛出并阻止原 backtrack_prototype 返回失败记录。close 失败不是 closed=true，也不是本次成功。

## Trace：剩余额度与单字节探针

trace_line 请求 min(16 MiB, 128 MiB - data_bytes) + 1。实际返回先进入 bytes_read/data_bytes/sentinel_bytes，然后才核换行与限额；触发探针或缺换行立即失败。单行拒绝不会再额外消费一个完整 16 MiB 块。

完整 32 行后 trace_eof 仅请求 1 B；尾随字节同样进入实际计数并拒绝。成功时核原 raw extent 和 EOF；失败后的正常调用链进入 abort，没有 fallback 或下一卷继续。每卷 opened、line/EOF calls、bytes、close 和 complete 保留。额外 1 B 是公开的越界检测范围，不是提高原数据额度。

## 差异与来源的实际字节核验

REVISION_02.patch 为 23359 B / 9316fc250ebba2656f841ae49d434eab3d7531b88fada80555117564368bd837。按旧全文逐 hunk 检查旧位置/上下文/增删数，3 个修改源重构后均与候选全文相等：baseline_io 3 hunks、baseline_blocks 2 hunks、baseline_reuse 6 hunks。

另 5 个 Python 文件 baseline_state、endpoint_pass、backtrack_runtime、backtrack_prototype、staged_work 与 v1 逐字相同；因此本次没有改写来源完成门、26 数组合同、命中零新 forward/role-copy 口径或原候选与 witness 的执行路径。

候选 15 件完整首读和末读的 size/SHA256/text 全部相等。相关精确身份和比较结果见同目录 SOURCE_BINDINGS.json。此次仅字节比较，没有执行上述三个方法或任何反例。后续父端必须消费这些新增的预约/失败/trace 字段；是否已做到由其实际交付源码另行审查。
