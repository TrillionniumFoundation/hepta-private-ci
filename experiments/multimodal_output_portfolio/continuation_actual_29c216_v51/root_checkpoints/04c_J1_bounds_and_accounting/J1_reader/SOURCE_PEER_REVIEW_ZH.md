# J1 保存读回器独立源码同行

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY：所审范围没有确定必须修改的执行或准入缺陷。** 冻结 reader `935cbe5935dc8323e2a820343144448ac1d01a525c92c84699f9e0ff8c1d4753` 可继续由 root 按其原合同读取实际 af26 生产原件；本报告不增加准入条件，不修改作者文件，也不代替实际 reader 终态。

本次仅原文阅读、文件哈希、完整源码 ZIP 字节/CRC/EOF 检查和 AST/compile；没有导入候选模块、执行 helper/reader/模型/算子、调用 H 或写 Git ref。实际 reader 结果仍为 null。

## 范围与身份

全文范围为 `source/` 的 25 个 Python 模块及 `controls/MAKE_INPUT.py`，重点独立核查 `reader_io.py`、`retained.py`、`pages.py`、`report_shape.py`、`saved_graph.py`、`saved_words.py`、`gain_dense.py`、`endpoint.py`、`reverse.py` 和 `prefix.py`。同时沿实际 producer 的 `j1_joint.py`、`j1_reverse.py`、`j1_retention.py`、`j1_readback_pages.py` 核接口；原 producer 其余文件的完整哈希核验不是全文件语义审阅。外部安装器本次仅核原字身份和 AST，root 已单独全文审阅并实际安装。

独立元数据结果：65 payload、66 个源码 ZIP 成员、50 个包内 Python AST 加 1 个外部安装器 AST，0 warning。19 份 producer 原件与 af26 原文件逐字相同；af26 完整 603 payload 全部匹配原 manifest。7 个纯读回 helper 的继承 pins 与父文件原字匹配。总计 779 项源身份/元数据检查，详见 `STATIC_METADATA.json`。这不是 779 项科学测试。

运行时 `pipeline.source_contract` 重新检查固定完整 af26 source ZIP、604 成员及每件 current source 原字，并检查 point58b6、allocation 与 provider08d 的完整 manifest 关系。reader 不通过导入 af26 获得这些结论。

## 完整保存图与分页关系

`Archive` 先按实际 descriptor 对整个原 ZIP 流式 SHA，再检查严格成员集合、单件尺寸、CRC、EOF、每件 SHA 与完整 ARCHIVE_REPORT；末端继续检查已打开原 fd 的稳定身份。不是只读 RESULT 或依赖生产 passed 字段。

`Retained` 重新读取完整 CAS 目录，核压缩流 EOF/尾部及解压原 SHA；每个完整 entry 的 schema、序号、phase、run identity、原 comparison 与 six-field ACK 均关联到实际原件。成功路径还要求所有 evidence 成员被对应目录、page 或 entry 解释，不静默放过额外图。重复 candidate 只允许指向完整已保全的先前来源；该引用不代表生产计算曾被跳过。

`GraphView` 保留 list/tuple、Fraction、F64 原字、dtype/shape、完整字节池、类 registry 和逻辑 ref。CAS 可共用不可变 storage，但独立 bytes pool slot 会建立独立对象；同图重复 ref 继续由 memo 保留共享。dense 标量 tuple 逐实例展开，相同内容的不同对象不被当作同一 alias。stencil 的每实例引用及跨边界限制保留。跨 capture 的来源等值比较不会伪称跨图 Python 对象身份相同。

`PageAudit` 按各 pre-target ACK 的真实前缀截止重建报告，逐个读取不超过 64 KiB 的原 page/比较原件，核原逻辑图、条目顺序、类型/alias 形状及完整 word hash。64-report 分页不能把未来 INDEX 的条目提前算入 seal。before/after 两次 seal 分别对应自己的全前缀；最终全档检查仍独立完成。原 graph/type/实例/访问数门均未删除。

## 同父端点、反向与固定文本支持

`endpoint` 将两个端点的共同 parent、四个实际 16-tick 物理分支、对应 cache、raw/output 双 carry、四模态 flow、候选/exp/expm1 ACK 和节点 identity 连接。selected flow 以外逐词保留原 raw 与 output；完整 400-state 在物理 carrier 和 flow 间关联，不能用局部 head 代替。

`prefix.packet_geometry` 独立重核原 UTF-8 文本的字节位置、完整 missing-mask 和 packet identity。随后只有原合同指定的前四个 missing byte 位置参与 ASCII 33..126 的 flow support；完整 mask 没有被裁切后拿来冒作原 packet。三个数值模态仍用各自完整 missing support。这与原 composer 只填 missing 槽的含义一致，不是改写已观察字符。

`reverse` 连接实际同一次 forward 的 8 个 candidate PB、2 个共享 child readout PB、2 个完整 physical trace PB、1 个 common event PB 和 root readout/initial/input 的共享祖先。原 seed、raw/state 全零初始种子、支持索引、forward receipt、物理 terminal seed 和参数来源均有对应原件。gain 的 raw 与 drive 两通道分别保存，最后按原顺序相加；十一参数块、四个 common candidate 参数祖先以及 embedding 的两条来源保持。保存加法/seed 比例的逐词检查不被扩大为对非线性导数公式或所有原 IEEE 算术的独立证明。

其余接线保留原 23 callbacks/6 commands/3 contexts、完整 native 关闭、三次 C0 输入与唯一 smooth VJP、六 bundle/24 payload、各次 seal 后的旧 target release、hard 与 smooth 分栏、一次保存 KKT witness、真实 selected-J 与 Stop 的比较。fees 是原规范费率，既没有二次扣取，也不被称为实测硬件成本。

## 资源、异常与终态

固定 reader 工作 7200 秒、关闭 900 秒，内部绝对上限 8100 秒；normal 8400 秒；CPU 7200/8100 秒；AS 6 GiB、normal memory 7 GiB。输入 ZIP 9 GiB、单成员 64 MiB、100768 成员、8192 captures；自身报告 512 MiB、ZIP 576 MiB。96 MiB CAS 与 6 图 LRU 只是缓存计费门，不是总 Python heap/RSS 的证明；语义阶段持有的完整对象仍受 AS 硬门约束。没有根据 AST/源码给实际耗时或容量通过结论。

工作截止先锁存同一个 `min(entry+8100, close_start+900)` 关闭期限，再抛异常；关闭期 SIGALRM/SIGXCPU 和最后退出使用硬 `_exit`，不会取消计时后把解释器 finalizer 留在期限外。没有子进程或自动重试。

主错、报告保存错、源/输入复核错、原 archive 末端稳定性错和输出归档错都进入失败结果；不会保持成功 receipt。完成的输出先 file fsync、parent fsync 和全字回读再计为保存。硬截止只保证此前已耐久的前缀，不能保证任何错误发生后都能制造完整新 archive/receipt。

failure 模式要求实际失败 normal，并完整读存在的原 archive。它只验证原 comparison 已通过的图与真实 ACK；缺失/拒绝 comparison、未入 index 的诊断写入可保留原字，但不获完整图认证。没有原 index 就明确 `typed_prefix_available=false`。它固定 `producer_succeeded=false`、`experiment_decision=null`、`all_success_semantics_verified=false`；reader 成功读到失败证据不能把生产失败升格为实验 PASS。

## 未由本片闭合的实际范围

root 仍须提供真实完整 normal/request/start/status/logs、receipt、archive/report 和实际 root review 原件。成功模式先要求 producer succeeded/exit0/full/durable；失败模式走独立语义。上游 F 与旧 native 资格的大归档本片不重新全量读，依原已准入来源关系；这已在报告字段中明确。保全当前 source/保存字节、核已有 KKT witness 和有理/逐词关系，不等于重新运行模型、codec、目标、native 或证明全域优化/硬 codec 梯度/外部 adoption。

**本片不要求修改 935cbe，不要求再跑 producer，也未执行独立 reader。**
