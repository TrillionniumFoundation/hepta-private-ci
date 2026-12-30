# 已保存初态测度归因：f4 完整实际 reader 之后的独立诊断

本包是新建的保存数据消费者，尚未执行。它要求原 `f4cb89` producer 和原完整 saved reader **均已实际成功并获根准入**。本包不调用原 reader、`jwr_risk`、V2 diagnostic、模型、native worker、codec、目标加载器或任何平方根函数。

**当前入场被真实失败阻塞。** 冻结前原 f4 作业 `1a2c4691552-49c7-1b862` 已以 exit1 结束，完整日志的 receipt.passed=false，主错及关闭错均涉及 legacy source-after。本包保存该原文并保持所有成功门；它不是旧失败归档的资格补签器。若后继 corrected producer 使用新 source/root，须先获得其独立 saved PASS，再以明确新身份修订接入本诊断。模板保留 null/false，不可据此派发当前诊断。

新入口为 `source/RUN_SAVED.py`。依次执行完整两档字节核验、原 normal/receipt/source/RESULT 联接、完整 current 与两个候选槽的字段联接、保存 F32 坐标差整数重核，以及定理 c4349 的有理数诊断。旧 source、结果、paid J、选择和 owner 均不改。

## 实际前置条件

输入必须包含下列真实原件的完整 descriptor；模板中的未知 size/SHA/actual 均为 null：

1. f4 producer 的完整 `ORIGINALS.zip`。
2. 原 f4 saved reader 的完整 `ORIGINALS.zip`、`ARCHIVE_REPORT.json`、`RECEIPT.json`。
3. 原 saved reader 的 request/start/status/logs 四个完整工具原文。
4. 根对该实际 saved reader 的完整准入文档。新 root review 逐字绑定该文档 descriptor、原 saved job id 和新输入 identity。由于根准入文档尚未产生，本包不猜其未来内部 schema；新 review 明确承担其语义准入，原真实 normal/result/receipt 另由程序逐项验证。

producer 的 report、receipt、四 normal 和完整 467 成员 source ZIP 从原 saved archive 中读取，必须与其原 `INPUT.original.json` descriptor 全字匹配；不能替换成更早的正常输出。原 saved RESULT 的 producer archive/result/binding pins、完整成员数、完整展开字节和 source before/after 必须与这次重新读取的原件完全一致。

## 新计算及结论含义

对每个实际完整 trial，保留两行完整值区间、实际 p/p′、三份原保存初态 enclosure A=U(p,v)、B=U(p,v′)、C=U(p′,v′)，计算：

\[
\Delta p=p'-p,\quad D'=\max\{|\ell'_0-u'_1|,|u'_0-\ell'_1|\},\quad E=\tfrac{21}{20}|\Delta p|D'.
\]

新转移界为 `[C.lo−A.hi−E, C.hi−A.lo+E]`，直接固定旧测度界为 `[B.lo−A.hi, B.hi−A.lo]`。程序必须取交集；空交集使整个本次诊断 FAIL。另核原 reweighting 区间与 `[-E,E]` 的交集非空，且逐行混合下界不超过已知 upper。

逐行下界使用 `a_i=trial_row_i.lo−current_row_i.hi`，输出 `(a0+a1)/2−|a0−a1|/4`，适用于混合正负变化。第二份新核验代码使用四角差值、带符号乘积绝对值和两个极端权重最小值检查新报告；不调用第一份构造函数，也不调用原风险 checker。

结论分为 `STRICT_POSITIVE`（lower>0）、`STRICT_NEGATIVE`（upper<0）和 `UNKNOWN`。未分离或零区间归 UNKNOWN，并保留 exact-zero 标志；不能解释为下降。逐行混合下界独立保留，不事后据它重选候选。

current 是原参考点，保存实际 p、两行值及 D′，其 Δp/E 和同一实际操作数的自差为精确零。未形成完整端点的两个预注册 HOLD 槽仍逐一列出，U、counterfactual 和归因不可用；不会填零或过滤掉。

## 0 old-checker / 0 sqrt 的严格范围

本程序仅以新的 stdlib 模块启动。运行时拒绝任何 `jwr_*`、`jw_*`、`td_*`、`ow_*`、`iw_*`、`gc_*`、NumPy、Torch 或原 f4 目录中的模块进入 import 集。

完整旧 typed 图、所有风险点/区间、原 primitive 词、模型/native/codec ABI 和原完整 ACK 值关系，依赖已实际通过的原完整消费者。新程序重新读完整两 ZIP 的每一个字节和每一成员 SHA/CRC/EOF，但**不会重新物化旧图或重新验证平方根证明**。选中 ACK 的 sequence/label/phase/run identity 和原 entry 头、原 compact 值与已准入 RESULT 的字段关系会在本包重新核对。两种资格不能互相冒充。

新 F32 算术仅重核保存词：最多两候选 × 6,144 个坐标差，逐单元 max 和 L2 与原返回相等。初始两个坐标必须是各行完整 projection ticket 中 text unit 的第一坐标，F32→F64 数值及 signed-zero 均对应。由实际词得到 `|Δp|≤(|Δe0|+|Δe1|)/8≤1/4096`，而非由 W 参数范数代替。计算没有新 projection、normalization、梯度或风险点。

## 执行与保全

新 namespace 为 `/data/HeptaRuntimeTasks/ndu-initial-measure-saved-attribution-29c21622-v1`，输出 `first_attribution_v1`。独立 source installer、metadata draft、根 review、metadata final 和 reader 各有独立 key。根只把 draft review 的六个 flags 和 passed 从 false 改为 true，其他字节语义字段不改；final 创建实际 INPUT/NORMAL，但不派发它。

reader 单 CPU、nice 15、AS 3 GiB、normal memory 4 GiB；work 1,800 秒、close 300 秒、absolute 2,100 秒、normal 2,400 秒，CPU 1,800/2,100。完整 producer 档上限 35 GiB/600,256 成员；原 saved 档上限 3 GiB+16 MiB/8,192 成员；单件 128 MiB。新原件/索引/报告总帽 1 GiB、12,288 文件，free disk 3 GiB。完整图不裁切；超帽、超时、内存不足或任何来源不一致均 FAIL。这是明确上限，不是承诺最坏输入能在预算内成功。

所有成员检查逐行写入 ≤64 KiB JSONL 批次；每个新诊断 trial 完成后单独 fsync 保存。工作错误先进入同一绝对关闭期限，保留失败原因和已 durable 前缀，继续尝试 source/input after、完整输出 ZIP_STORED/CRC/EOF。硬关闭只保证此前已 durable 的前缀，不声称任意故障都能完成全档。没有自动重试。

## 本包不作的推论

固定旧 p 的下游变化仍包含原 endpoint 的状态、law、policy 和费用效果，不是纯生成质量因果效应；两行不代表总体分布。本程序不把条件 VJP 当 hard codec 或 IEEE 程序导数，不把 own-policy 区间当最优值，不改变原 paid J 独立门、双门选择、Stop/reset/time/cash 或实际 owner。actual 留空，未来执行由根唯一派发。
