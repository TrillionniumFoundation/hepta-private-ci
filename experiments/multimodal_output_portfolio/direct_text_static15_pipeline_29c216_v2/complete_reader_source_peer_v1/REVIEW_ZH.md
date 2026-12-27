# Static15 V2 完整只读验收器：独立源码审阅

## 结论

在本报告明确覆盖的冻结源码与输入元数据范围内，**未发现阻止 root 按原协议执行一次只读验收的确定源码或 ABI 阻断**。不要求修改作者已封存的源。这个结论只接受一次原件审计器的实现范围，不表示两份原科学归档或 458 个保存图已经由本审阅执行验收。

审阅绑定 `repo_audit_direct_text_actual_readonly_v1` 的 HANDOFF SHA256 `801447149b238a92a0cc6ffdb1ebf465df571341f9d609a99d6aec682a69ac02`，源 manifest SHA256 `74871c64fc660ce511e6358d6e7cd29a819c48b37294ea579c9064deaacd2c2b`。五个运行 Python 共 102,751 字节，逐件身份见 `BYTE_READ_INDEX.json`；五件及 234 行安装器已全文读完。独立标准库元数据/AST检查共 **364 项通过**，另核 30 个直接 DATA_BINDINGS 记录都与完整源 MF 相符。没有导入这些运行模块，没有调用 GraphView、NumPy、任何候选、模型、codec、native、CE 或目标读取器；没有 H、Git、Rust、CI 调用。

## 本次核对的原件身份

| 层 | 固定身份或数量 | 本次审阅的含义 |
|---|---|---|
| 科学源 | MF `833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c`；149 件含 MF | 本地 148 payload 全字节 hash 与该 MF 核同；只对后文所列关联生产者代码作全文或指定范围审读 |
| 原科学 normal | `1a2b9622f20-49c7-1475`；stdout 648 B，stderr 0 B | 已对本地保存的原 REQUEST/START/status/logs 做独立标准库解析与完整流对应检查；没有重新查询远端 |
| 原 science ZIP | 59,128,195 B；1,865 成员；`f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85` | 审阅其固定 pin 和将来执行的全量验证路径；本轮没有打开该 ZIP |
| 原 outer ZIP | 159,333 B；11 成员；`c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690` | 同上，不把目录声明计作成员正文已读 |
| 新只读源包 | 56,083 B；19 成员；`29fa2ae21dd80482a6de070544b58ac8ad708e745b47c3cdf5e9d5330a2edcf6` | 本轮已完整核 SHA、CRC/EOF、成员集合及与本地原字逐件一致 |
| 新运行闭包 | source 12 件含 MF，其中 Python 5 件；安装器另 1 件 | 五模块与安装器 AST/compile-only；未执行其中任何模块体 |

上述正常原件包括大整数请求 fingerprint，沿原文本保留，没有经过 JavaScript Number 重建。原 stdout 的 `text` UTF-8 与 `bytes_hex` 解码恰为同一 648 B，offset/next_offset/size/eof 与 status 的 seen/stored/synced 均匹配。

## 归档、CAS、图和结束门

`audit_io.Archive` 先以 O_NOFOLLOW 打开一个只读 fd，核固定完整长度/SHA，然后逐成员读取 SHA、CRC 和 EOF。成员名、重复名、重复 header offset、目录/特殊类型、加密、压缩方法、单成员和展开总量均有门。末尾另核精确 EOCD、无 comment；关闭时对原 fd 状态和原路径全文件 SHA 再检查。它不把 `ZipFile.namelist()` 当成实际成员校验。外层 SCIENCE_ARCHIVE_RECEIPT 的完整文件清单也与独立读取结果比较。

实际 namespace 由源码显式组成：17 个顶层 science 控制、149 个 frozen source、3 个 evidence 控制、458 个 entry、1,230 个 CAS blob、8 个 payload，合计 1,865。外层 11 个裸顶层成员按固定集合校验。不是扫描任意旧项目或旧 197 MB Direct 归档。

`cas_reader.Retained` 对全部 1,230 个压缩 CAS 逐个核压缩 SHA、解压后长度/SHA、zlib EOF、无尾随或未消费数据，然后才建立 entry/label 索引。GraphView 的每个 part、array/bytes pool 都由完整已绑定描述符取得，数组为原 buffer 的只读视图；有对象 dtype/结构 dtype 拒绝、shape 与 byte-count 检查。所有图的 pool 可达性、唯一 node、完整 node stream、别名、无环、深度和访问数都验证。最后要求全部 CAS 均被图访问。没有静默跳过大图。

`inert_graph.py` 的 12 个只读函数与冻结生产者 `vendor_parent/runner/mm4_typed.py` 的函数 AST 独立逐件核同。27 类名称及字段顺序与 16 个原来源的真实 class AST 核同。保留 tuple/list/有序 dict、F64 原字、Fraction、NumPy scalar、数组形状/顺序及 alias；字典键先解码再取值。没有 Encoder、admitted_classes、restore_live 或 compare_original。返回的 class 只是带 `__retained_class__` 名称的字典，不能运行 property 或任意类构造器。

每张图的独立完整验证返回写入 `TYPED_GRAPH_RETURNS.jsonl`、flush/fsync 后才与原 FULL_TYPED_READBACK 比较。普通错误进入 FAILURE、RESULT、PROCESS；归档最终身份或源后验失败进入 finalization_errors。compact 失败另记 archive_error，最终 receipt/退出码不能仍然通过。原归档和生产者输出不写入。进程硬杀或存储已不可写时不保证能凭空生成失败原件，外部 normal 与完整两流仍是最后必需门。

## 调用计数与科学禁止边界

独立 `check_calls` 把每个 Recorder 行的 5 个完成标志、请求/返回 ACK、原 label、实际完整 request 中的 id/args/kwargs/work/reserved 和各资源维度对应起来。请求顺序允许源码中的嵌套 codec 调用；不是错误地要求外层 return 先于内部 request。402 个请求/返回 capture 必须互异，余下 56 个 snapshot 必须与冻结 label 多重集完全相同。

| phase | named calls |
|---|---:|
| admission | 2 |
| public_restore | 65 |
| owner_restore_and_replace | 23 |
| fees | 3 |
| fixed_endpoint | 78 |
| saved_reference_comparison | 21 |
| exposed_exports | 6 |
| original_smooth_forward | 3 |
| 合计 | 201 |

`2 × 201 + 56 = 458`。保全图/fragment/CAS 数不被当成额外模型调用。18 个 work 维度按原 Recorder 的 reservation 与 returned_work 核对；原 scalar residual work 计数仍不是全网络 CPU 指令数。本审阅执行的 364 项是字节/AST/控制元数据检查，不是这 201 次科学的重放或新增资格矩阵。

新 reader 的导入只闭合标准库、NumPy 和自身四个辅助模块。NumPy 用途限于原字 view、shape/dtype/byte 投影，不调用科学前向、argmax、quantizer、导数、exp/log/CE。目标只在原 science archive 已保存的三个 export raw/parsed 返回中被核对；代码不把这些原 pin 的 path 传给 open/stable。compact 只导出身份、顺序、标量结果及 hash，不复制原 target/export/terminal 正文、CAS 或硬 payload。

## owner、8-payload 门和 752 原字

`saved_owner_words` 将 base 的 23 块共 829,287 个词、kernel 两块、old after 11 块及 beta/source 身份对应到原 metadata 和保存的 `freeze_words` 返回。替换后两个 T 数组共 6,392 个词必须等于冻结参考参数文件；九个非文本块（I/A/V 六块、drive、critic 两块）保留原字。只核保存字，不重建 owner 或调用 seal/forward。

新 generation proof 的 schema、两行身份、mask 15、两个 row seal、complete graph ACK、cohort seal ACK 和 typed prefix 均检查。完整图与各 row/common-static/frame/output/composed/history 相联；8 份 payload 在 archive 原字与 typed graph 原字之间逐字比较。seal 必须在新 export admission/request 之前。旧 128-payload gate 没有被调用或放松；旧两次 joint seal 保留历史含义。

所有 `2 × 4 × 94 = 752` 个保存 text logit 都经原 F64 byte 表与八个参考返回逐字比较。选中位置、features、原 head、beta、packet/composed/state 身份以及保存预测也对齐；预测正确性从原保留值做身份交叉检查，不重跑 firstmax。六份 I/A/V payload 对照原 after 的完整 bytes/SHA；T 允许变化。八个目标字符相符不等于全文或总体质量提高。

inert Memory 不能调用原 `visible_count` property；实现用保存 `values` 与 `missing` 元组长度之差，恰对应生产者 property 源码。各行 16 个 static 费、terminal/current/dynamic_root/critic 费均沿原 Fraction 与实际 emit/refine F64 字展开核对。没有重定价，也没有将 nominal price 与历史 F64 乘法词混为一物。

## 保存 hard/smooth 关系

hard 两行 `joint = sum(per_modality)/8 + min(per_modality)/2`、`joint - static_total[15]` 及一次到保存 context-input F64 的转换逐项核对。smooth 只取原 terminal provider 的完整返回，核原 gross Fraction 减同一 static 费、输出/terminal 身份、output-gradient 数组形状和完整原字 pin。两种 context CE 的请求数组、返回 value/posterior 和最终 RESULT/完整 pipeline snapshot 相互对应。

这些检查不重新求 CE、不再解码 payload、不调用 reward/terminal provider，也不重算任何 output-gradient。只做已保存值的 Fraction 账目、原字投影与结构相等。由此可以认证原结果链的一致性，不能独立证明原评分算法实现正确、普通 F64 是严格实数包围，或对未曝光 N7/holdout 有效果。`RESULT` 里的收益不是新验收器的通过条件。

## 安装、预算、范围澄清

安装器固定写入新的 `/home/qian-qi/work/ndu-direct-text-static15-readonly-29c21622-v1`。先查父目录所有权/祖先无 symlink，以 exclusive mkdir、`xb`、file 与 directory fsync、完整读回安装 19 件；不执行 reader、不打开 science archive。固定 bundle、wire、preparer 和 normal `-c` 原字彼此一致。5 模块 AST 不调用 module body，旧科学目录/源码不写。失败保持已写前缀，不能自动换 key 重来。

只读运行保持 CPU 360/390 秒、AS 2 GiB、工作墙时 360 秒、normal 480 秒、1 CPU；compact ≤32 MiB、展开 ≤96 MiB，检查流和事件流各 ≤16 MiB。上限不是性能保证；原 graph 较大，真实完整运行的时间/峰值须由未来 normal 证明。本轮没有预先宣布该运行已经成功。

一处非阻断文字精确性说明：协议第 3 项把 37 个本地原输入统称为“按 DATA_BINDINGS 绑定”。实际 `DATA_BINDINGS.files` 是 **30 件**；另外 **7 件 reference_control 原件**处于完整 149-source manifest 并由原 producer 的 `_reference_controls` 准入。新 reader 全部按 149-source 原字校验，因此七件没有漏保全；只是并非 37 件都直接列于 `DATA_BINDINGS.files`。不需要修改冻结代码或重跑科学，可由本报告补充口径。

环境门只认证冻结 Python 与两份指定 NumPy 文件及版本/路径；原 LOADED_FILES 控制完整保留，不等于本轮对整个 OS/所有动态库重新核验。任何完整图/ZIP/normal 实际结果必须在 root 后续一次运行成功并完整收取之后另记，不能从本静审报告推定。

## 有限时域排版 errata

另一个任务已在独立 `runtime_hia_absorbing_poisson_finite_horizon_errata_v1` 封存。原 THEORY 第 5 节缺少两个显示加号；正确式为

\[
D_{k+1}\le \frac{D_k}{1+\rho h}
 + h[\delta_k+(K_J-\rho)E_k]
 + \frac12(K_J-\rho)M_I h^2.
\]

原代码 `next_loss` 已是三项相加，本轮另以 AST 与预期表达式核同，没有修源、调用公式或更改冻结 manifest。该 errata 的 HANDOFF SHA 为 `0d1bb3a6bfa45d2a63e7124defe9e40d63527bc09bac025484a3190f01c235ed`；有限时域原 MF 仍为 `a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614`。
