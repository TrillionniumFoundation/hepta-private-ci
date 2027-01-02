# Schur 批次提交：字节等价、持久前缀与期限证明

## 1. 范围与不可外推的结论

本包是原 record-flush R1 的独立控制修订。原树为
`5b971b63b1f610cfc0b59117f18ec9c8b75f267f`，冻结 SHA256 为
`aa96b7064f6808e13e02f5fb631bc3eeca8c0e382135ab495c30d48af6f60996`。
新身份为 `wsp-bd719729-same12-matched-execution-v5-batch-commit-r1`。
原任务、原不完整前缀不覆盖、不续跑，不利用部分 BP 点替换原身份回退。

原实际外部成功退出；DIRECT 完成，BP 只完成56/128，仍是
INCOMPLETE_NOT_COMPARABLE。本修订没有运行优化器，没有证明能在原期限完成128步。
实际新测试仅为18个合成字节 I/O 控制例。

保留原12参数、379行、384 TRAIN、目标、原父预算、128次BP计划、
每次最多64轮投影、warm working set、Schur核验、全部独立KKT、
梯度/误差读数、F32固定路径及身份回退。RESOURCE 的 AST 原字相同：
每臂240秒，worker515秒工作/525秒退出观察、CPU480/488、AS512MiB，
owner540/570秒及原CPU/AS，外部600秒加1秒清理；
science20MiB/480文件、run23MiB/512文件。没有新增holdout、模型、C.score、
task RNG或科学任务。

## 2. 新合同不能冒充旧逐记录持久化

原代码要求每个逻辑调用引用的token已fsync。直接删同步却保留该字段会产生假声明。
新合同允许完整且真实读回的staged字节服务同进程后续编码；只有经过数据先行commit，
才记为durable前缀。硬退出后不自动升级尾部，不沿旧身份恢复计算，
不凭某个输出文件存在就判科学成功。

具名文件仍用原control.create：O_EXCL/O_NOFOLLOW、全写、文件fsync、目录fsync、
全文原字读回。若其envelope引用staged token，具名文件返回仍不代表跨文件依赖已提交。
CHECKPOINT是依赖一致性的边界。

## 3. 三类前缀

- **complete/staged**：完整token/journal记录全写并真实读回，数值内容未丢弃，不声称持久。
- **data-fsynced**：本批关闭的token/journal文件身份核验、fsync、全文再读回，
  以及数据目录fsync全部返回。
- **returned-commit**：之后create-only写CHECKPOINT，其文件及目录fsync和全文读回返回，
  才推进内存committed前缀。

公开API返回可只是staged；最终成功必须complete==committed，再通过原postcheck及外部终态。
任何编码、写入、完整性、额度或同步异常均使对象poisoned：以后禁止写入及再次commit；
close仅关句柄并失败。worker在final close失败时保存只读内存failure_state，
包括最后已返回commit、complete/committed计数、预扣字节、poison原因，无I/O重试。

SIGKILL/os._exit可能来不及写failure_state。所有原文件和不完整尾部仍需外部保管。
磁盘上完整marker存在不证明其自身fsync已返回：测试覆盖“全写marker后fsync失败”，
文件保留而committed不推进。恢复只能报告经链/成员原字校核的可读前缀，
不能虚构旧callback返回或外部成功。持久性仍以pinned Linux文件系统/存储遵守fsync契约为前提，
不是抗任意介质损坏证明。

## 4. 编码、引用与读回

evidence_decode仅改文档，算法不改。所有长字符串仍用原canonical字节及原SHA索引。
每次引用仍重新打开真实文件，读完整记录，核dev/inode/size/mtime/ctime/mode/nlink、
全文SHA、ordinal及完整token，再按原顺序恢复整个逻辑JSON并与原canonical bytes比较。
没有用内存token代替文件读回。

新journal writer还为每个已写记录增加完整segment读回；关闭chunk时核全文增量SHA与实际全文。
token关闭时也核全文，提交时再核稳定身份和全文。原具名科学结果及二进制格式不改。
CHECKPOINT/PERFORMANCE是新控制证据，不要求与旧控制字节相同；journal ordinal/kind/payload
的数学内容保持，原monotonic观察值会改变。不声称两次实验的全部JSON字节相同。

## 5. 数据先行提交与失败窗口

一次commit顺序固定，任何一步异常即停止，不恢复性重试：

1. 关闭token及journal append stream，核完整文件身份/SHA；确认目录没有未注册、
   符号链接、非普通或多链接文件。
2. 必要时保存原预算内性能快照；预查下一marker完整字节/文件额度。
3. 先对本批token文件fsync并完整读回，再对journal文件同样处理。
4. fsync science目录，保证依赖名字同步先于marker写入。
5. 用原具名文件写法create-only保存marker：previous身份、新关闭成员描述符、
   complete计数和提交原因。
6. marker文件/目录同步和全文读回返回后，才推进committed并清空pending。

若marker已全写但自身fsync/目录同步失败，data-fsynced可能推进，
returned-commit仍为旧值，worker必须FAILED；原成功marker不覆盖。
禁止将“文件存在”混为“提交返回”。

## 6. 固定批次政策与额度

触发规则不看目标/质量：累计128个完整逻辑调用，或上次commit后预扣字节达到1MiB；
另在每第8个BP projection文件、ARM_RESOLVED、RESULT、最终close提交。
projection文件边界不是完整BP step边界，后面可能还有warm capture/诊断。

最多64个marker，各<=64KiB；性能快照最多18个，各<=64KiB，
只在原每8个projection及最终close保存，不随所有自动commit重复。
64是新控制调用上界，不是增加原20MiB/480文件额度。全部marker、快照、token、
journal、具名文件共同计入原上限，额外证据可能令任务失败，没有保证预算必够。

阈值在完整调用后检查，1MiB不是硬退出时尾部绝对上限：最后一个调用可跨阈值，
也可能只部分写完。绝对界仍由原20MiB/480文件和每次物理写前预扣完整尝试保证；
不退款，不忽略失败尾部。这里统计应用payload字节，非文件系统元数据或块级写放大。

最多持有一个token append FD及一个journal append FD，同步/读回逐文件开关；
没有批次无界FD、新进程或线程。

## 7. 数学共同前缀与期限

BP、dense_qp、Schur、warm、KKT、reverse graph、原数据构造、F32模块逐字不变。
science.py仅增加三处barrier；删去这三句后AST与原文相同。
三处是fixtures、共享构造、每臂最终F32目标写出后，均在原a.due()之前。

所以arm不能先宣布成功，再把依赖证据同步移到240秒外；提交后仍过原deadline门。
最终结果/身份回退收尾位置沿旧版，全部继续计入worker/owner/外部预算。
聚合同步不会使I/O免计时。

共同输入和实际解释器/数值语义相同、没有额度/期限/IO异常的共同完成前缀上，
初态相同；新控制仅编码/读回/同步已经给出的值，没有反馈修改点、梯度、工作集、
dual、drop/blocker或目标，因此按原数学调用序列归纳，下一数学状态相同。
新增observer不参与算法。此命题不保证不同wall执行停在同一步，不证明128完成、
全局F32最优、质量或NDU改善。

## 8. CPU/wall观察

旧采样顺序wall→CPU→rusage，样本不同时；短区间CPU差值可大于nominal wall差值。
不能修改旧数据或截断CPU。采样顺序/观察开销与该现象相容，但现有记录不能确定全部原因。
process CPU是进程累计时间，单CPU配额也不等于瞬间严格单线程。

新采样顺序wall_before_cpu→process_cpu→wall_after_cpu→rusage。
起点bracket为[a,b]、终点[c,d]时，CPU采样瞬间之间的真实wall间隔在
[max(0,c-b),d-a]。仍保留原nominal wall及完整CPU，不强加CPU<=wall，
不把rusage context-switch/block-operation当作等待秒数或字节数。
所有区间仍inclusive，父子phase、token_encode_restore与其内部IO不能相加。

## 9. 验证与剩余准入

18项合成IO控制测试真实通过，最终源测试外部exit0约0.55秒；
覆盖staged/full-readback、旧新逻辑字节等价、提交顺序、128阈值、projection/step区别、
rollover、各种同步故障、partial journal尾部、篡改、未知文件、写前额度、
具名文件原门、poison不重试、CPU采样bracket。
只载入IO/控制模块，0 optimizer/model/Fraction/真实输入/H调用。
前一18项版本测试原件保留，第二次仅增加failure_state检查，均非科学实验。

仍需独立源审、Root实际metadata/runtime/文件系统资格、精确输入与外层绑定，
及Root单次明确科学准入。模板false。当前生产、旧任务、Git refs均未变。
