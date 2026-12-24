# 核心修订 02：读取预留、完整实际字节与首错保存

此稿是独立 create-only source-only 修订。core_review_v1 全13件保留，未运行资格或科学；本稿同样没有 import、AST、测试、模型、LP、HIA 或 Git 操作。

## 已确认问题

1. v1 文件读取在 stream.read 后才调用超限拒绝的 bump，因此最后已返回块可能未记 actual/event。原 bounded_npz.selected 的 NPY 返回后登记存在同样界面缺口。
2. 文件/trace 的 close 可覆盖先前读取或校验错误；abort 中的 gzip.close 可使主 execute 无法返回完整失败记录。
3. v1 trace.readline 始终请求16MiB+1，即使整卷128MiB余量更小；EOF的1字节探针也未留实际返回计数。

这些是源码边界缺陷；没有声称已运行的旧科学数据触发它们。原实际结果不改写。

## 本次最小机制

source/baseline_io.py 在每个文件或选定NPY成员读取前，按已知稳定stat/ZIP声明大小加1个EOF探针字节预留累计额度。admit先检查 actual + outstanding + requested <= cap，拒绝时尚无该次字节消费。
每个 read 请求都不超过该ticket剩余额度。返回后先更新真实actual与ticket，再作越界或语义检查；即使违反已预约范围，也保留实际返回数和first_rejection后失败。
正常EOF多预留的1 B释放；每个完成读取的reserved = returned + released。额度刚好用满且无法预留探针时保守拒绝，不扩预算。
NPZ只打开一次；固定闭合成员库存、普通文件/非加密/压缩类型/声明extent/CRC、原npy严格头/finite/完整payload规则保持。没有先另开一个ZIP预扫描而漏计第二次打开。
NPY返回计数描述交给Python的完整成员字节，不能冒称内部codec所有临时buffer字节；内部CPU/wall仍属于实际进程费用。
各byte字段分别保存 attempted/admitted/completed/failed/refused、reserved/returned/released/outstanding/max，以及第一拒绝。清理异常单列，不能替换最初read/校验异常。
只发生close错误时该操作仍失败，不能因为此前hash相等而返回成功；完整运行还要求所有预约闭合、无拒绝或清理失败。
cache hits/实际forward/cheap/CE/候选选择的正常语义未变。

## Trace 的原始字节边界

每行请求 min(16MiB, 128MiB-data_bytes)+1；前一部分是原data额度，最后最多1 B仅用于越界探测。
所有实际返回先进入bytes_read/data_bytes/sentinel_bytes；一旦出现sentinel或缺换行即失败且不继续下一行。
完整32行后另最多读取1 B EOF探针；若有尾随字节，保留该字节计数并拒绝。成功卷的sentinel_bytes为0、data_bytes等于原保存raw extent。
trace_reads保留每卷的open、line/EOF调用、实际字节、close和complete；中断卷仍完整保留已观测字段。
close只尝试一次；abort锁存cleanup_failure，不替换原failure。半卷/坏卷没有fallback。

## 已核模型准入

父 source/weight_inputs.py 的 admitted_model 直接调用 pinned_inputs.load_model。
同一固定父 source/pinned_inputs.py 创建 JointLowCost(...).requires_grad_(False).eval() 后，核STEP600全部参数/buffer身份再返回。
backtrack_prototype先完成三模型load，再调用BaselineReuse.admit；因此FixedState首次capture前已eval，未增加或伪造一个eval修正。
这仅证明固定源码的调用顺序；更广义纯函数条件仍由原理论、固定图审阅与每次状态门共同限定。

## 父端及资格的后继

父端将按预约总量、实际返回量和逐卷trace记录独立重折叠，不只读一个passed字段。
原124源、旧legacy_gate/RUNTIME/机械映射不变；explicit recovered_runtime仍单列同SHA新inode/nlink1。
复用原88有限资格的意图，并补小型字节预约/首错/sentinel以及缓存来源边界。正式资格必须绑定最终源码，由Root唯一派发；旧88回执不称本稿通过。
