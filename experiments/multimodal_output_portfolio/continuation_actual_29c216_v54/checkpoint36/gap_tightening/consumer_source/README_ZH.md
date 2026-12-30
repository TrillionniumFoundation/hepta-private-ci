# 已保存 allocation 点的独立上界收紧

这是固定 3dd6 八个条件分配问题的新 saved-only 消费者。它读取原 producer 的完整 52 成员 ZIP、原独立 checker 的完整 48 成员 ZIP，以及该 checker 的真实请求、START、STATUS、LOGS 原封套。原 producer job 为 `1a2c4de6647-49c7-1c5c5`，原 checker job 为 `1a2c4e3461f-49c7-1c674`。这些是已发生的历史来源；本消费者的安装、运行和结果仍为 null。

新入口只有 `RUN_TIGHTEN.py`，仅导入 Python 标准库。原 `allocation_core.py`、`allocation_run.py`、`check_saved.py` 作为完整归档数据被读回，从不导入、exec 或调用。没有新的 alpha、模型评价、梯度评价、平方根搜索、优化更新、native/HIA/模型调用。

## 完整来源关系

`data/HISTORY.json` 固定两 ZIP 的原路径、全档字节数/SHA、全部成员 pin 和原身份。所有检查使用 Python 原整数及 MCP `content[0].text` 原文；不消费 JavaScript 舍入过的 u64。

1. 原始 ZIP 前后完整读取，核常规文件、无 symlink 祖先、fd/path token、SHA、EOCD、完整 member CRC/EOF、唯一命名空间、全部 FILE_INDEX 及成员 pin。两份原 ZIP 整体复制进新归档，原件不移动、不重写。
2. 两归档内 carrier、数学源和传递依赖全树逐字比较；源 manifest、每个源正文、before/after token、carrier 内嵌数学 ZIP 全同。数学源固定 3dd6，carrier 固定 b70b。
3. checker 的四份真实 normal 原封套随新源码逐字保全。producer 的四份原封套来自 checker 原 ZIP。两条链均核 actual job、request/start 参数、原 stdin、成功终态、完整 durable stdout/stderr、receipt、archive 和来源。
4. 原 producer 的 `math_output/` 恰有 12 件。原 STATE、RESULT、8 TRACE、SOURCE_BEFORE/AFTER 与 checker RESULT 的 `original_pins` 全体精确对应。原 checker 的 40,147 项成功是本消费者依赖的历史资格；本消费者不重放其 root、PSD、轨迹或求解器证明。
5. 每 case 的身份、原 label/gap/records/updates 均与 checker 输出全字关系相同。固定历史为 333 个保存点、324 次原更新、5 项达标及 3 项 HOLD。新代码还保留 969 点/8 case 的明确上限，绝不抽取有利点或丢弃 average 点。

## 新计算及界限

对原全域 μ>0 的每个原点，计算

\[
u+\|\widehat g-\tfrac14(\mathbf1^T\widehat g)\mathbf1\|_2^2/(2\mu)+2e.
\]

μ、u、ĝ、e 均取同一原模型/原点，重新检查原四个区间被同一个 e 同时覆盖。投影范数另用 `Σ ĝ_i²−(Σ ĝ_i)²/4` 交叉核相等；没有调用原梯度函数。μ=0 时仍保留该完整点的来源行，明确记录未应用此界，不能除以零。

对每个原费用平面计算

\[
k-b_j+\max_i(r_i-d_i-a_{ji}).
\]

其条件来自同一已独立核验的原模型：全空间对称 Loewner `B≼0,C≽0,Q≽0,c>0,β≥0`。新消费者只核保留的 15 项/矩阵主子式证据非负与完整身份，不重算行列式或新增费用平面。

新 upper 是原 upper、全部可用点界、全部原平面界之最小值；新 lower、最佳点、target、旧标签和原 summary 不变。原最佳点的完整 JSONL 行另存 `BEST_POINT.original.json`，原 trace 也在原 ZIP 中逐字保留。新 gap 必须精确非负且不大于原 gap；不使用零钳制。各候选界、精确操作数、范数、误差项、源成员/行 pin 和胜出来源完整写入 `UPPER_SOURCES.jsonl`。

新标签只能为 `REFINED_GAP_AT_TARGET` 或 `REFINED_HOLD`。它们不覆写原 `BUDGET_HOLD`，不说明产生了新优化步、shared W 或 ordinary hard-codec 改善，也不外推整个 NDU 的全局最优。完整数学推导与独立审阅在 `provenance/UPPER_BOUND_THEORY.original.md`、`MATH_PEER.original.md`，原稿均未修改。

## 运行和保全

固定 ROG 专属 root：`/home/qian-qi/HeptaRuntimeTasks/ndu-allocation-gap-tightening-29c21622-v1`。源码安装与新结果都是 create-only；旧两个实际目录只有读取。入口不派生进程、不访问网络、不改变旧 source/labels。

工作 45 秒，首次结束/错误只进入一次最长 15 秒关闭，绝对 60 秒；CPU 30/45 秒，AS 256 MiB，单个当前 allowed CPU，nice≥15，FSIZE 64 MiB。正常外层 timeout 90 秒、memory 512 MiB、CPU 100%。计时从入口加载时开始，原件 SHA/来源/输出关闭全部计入预算。

原始输入全读累计上限 32 MiB，源树最多 48 件/1 MiB；两实际 ZIP 分别 1,246,691 和 298,063 B，展开总计 1,530,986 B。候选行≤32 KiB，每 case≤140 行；完整保全上限 40 MiB，单成员≤8 MiB，ZIP≤48 MiB。达到任一 cap 即 FAIL，完整图、数值或失败前缀不能被截断成 PASS。所需输入有理数的已保存最大整数位长为166；新门为512位/400字符，算术中间量上限32768位。未使用的原 trace 字段即便有3296字符长有理数也仍全部保全，不错误套用较小 operand 门。

这些是硬上限和失败合同，不是运行耗时或 RSS 足够的预先证明。Python 对象开销受 AS 门限制；不能因预算不足自动扩容或重新执行。

所有输入、源码、逐行上界、原最佳点及已完成 case 结果均先 fsync 再登记。失败保留完整已写候选前缀及 `FAILED_PREFIX.json`，不会重新执行。关闭仍检查新源码与两旧 ZIP 全字及 token 不变，并生成完整 ZIP_STORED、FILE_INDEX、ARCHIVE_REPORT。绝对截止只保证已 fsync 的前缀，不承诺截止后新写完整归档。

`RESULT.json.passed` 表示新保存算术主体完成；只有最终 `RECEIPT.json.passed=true`、正常 exit0、完整 durable stdout 及根完整回读，才能准入这次新实际。关闭失败不能由内部 RESULT 的成功覆盖。所有未来 actual 为 null，三项新 root flags 初始为 false，只有根审之后才填写并派发。

## 根操作

delivery 中有完整安装器源码、完整 source ZIP、固定安装 packet/normal 及 `NORMAL_TIGHTEN.template.json`。先审安装包，然后唯一安装；保留安装原 normal/START/STATUS/LOGS。运行前仅把该模板 stdin 中三项 root flags 和 passed 改为 true，其余字段和源 manifest pin 不变；actual 仍为 null。根负责正式派发和实际回读，本交付未运行此入口。

新消费者的独立审核与完整实际结果尚未由静态源码封存替代。对其新算术结果可直接从逐界有理数和原件进行保存复核，无须重新求解旧模型。
