# gate27 数据类消费与失败留存修复

## 结论

本次确认两个独立的 Python 接口错误，只修改资格器与 owner。修后的原 27 项菜单已在新的本地身份下实际完成，原 13 项精确拒绝及四项 document 接口检查完整保留。另一次独立本地检查使用原失败资格器与修后 owner：第一项真实 candidate 返回后仍抛出原 TypeError，但完整失败 RESULT 成功保全，首错未被序列化错误覆盖。

本包不是 AI395 新作业，也没有重放原 key。没有训练、Torch、模型、provider、H 或 HIA 调用。原 native 失败与原完整 journal 缺失仍保留；本地失败证据不能回填原进程已丢失的内存。

## 精确来源与两个根因

实际 runtime8 包是 Git e203589b341c52ec6e03028c353ac0cfab95cad9，75560 B / eab3bf52d908390c94f67b82bbb258a0fb883bcaa1959e50927ebf355f537fac。本包逐件核验这八件，并把原 launcher 接回实际 native freeze 的全部九个文件。原失败 17 件包 eeee032d128b6c290992df0c5b5e4f59409ec8d5，49305 B / 632dcc0419409e97688f2df64f9cdb2dde0f4f82266c4add952d7d495eed3113，原字收入 history。

1. `global_ndu_embedding.embedding_value` 返回冻结的 `EmbeddedValue`，并将同一数据类实例放到 `journal['prepared_result']`。原 qualifier 的 reference 用四次字典下标读取其 eta/scale，导致实际 `'EmbeddedValue' object is not subscriptable`。修后先要求两个对象的精确类型都是原 `EmbeddedValue`，再读取属性。没有改成接受任意字典，也没有改变旧 pair 的相等条件。
2. 原 owner 保留原 report 与单独的 `gate.json_evidence(report)` 返回值。原 report 中仍有上述数据类；原 `exact_value` 只支持 Fraction，故无论资格成功还是失败都不能完整序列化原 report。修后只增加数据类**实例**到 `asdict` 的转换，Fraction 仍使用原 numerator_hex/denominator_hex。数据类的 class 对象及其它未知类型仍不被这个新增分支接受。

`training_dyadic_gate.py` 的 `json_evidence` 本来就支持数据类，其 `compare_and_retain` 使用该函数先保留 witness。当前 `training_updates.py` 读取 `dyadic.accepted` 属性，返回类型接合正确。因此 gate149、当前训练 caller、joint/risk/embedding 三数学模块全部原字不改；不以修资格器之名改训练接受语义。

## 最小差分和运行身份

`REPAIR_ONLY.patch` 只涉及 `source/qualify_training_dyadic_gate.py` 与 `RUN_OWNER.py`。before/after 中九个文件完整保留；七个文件一字不变。after owner 仍保留旧 key 的文本，目的是给出准确的逻辑差分，**该 after 不是可以重派旧 native key 的请求**。将来的 native 修复版必须由 root/native 单独绑定新身份与实际解释器。

两个本地 owner 从同一 after 生成，各只把一个 operation_key 字面量换成明确的 local diagnostic key。完整差异及两个 freeze 均保留。解释器为真实读取的 Python 3.12.16：13363368 B / ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796。这不是原 AI395 Python 3.14.4 的替代身份。

## 实际结果

| 本地检查 | 科学/资格结果 | 真正 owner 与 launcher 退出 | 完整 RESULT |
|---|---|---|---|
| complete_fixed27 | 27 行；25 真实比较进入，10 direct 返回，13 精确拒绝，2 wrapper 算术返回，2 mock 比较进入；全部按原菜单通过 | 0 / 0 | 494233 B / ae9d6cebbd5b341915e25c12adab82eb42817d1ae67097c333459b5c1428891b |
| old_qualifier_primary_retained | 原资格器第一项真实比较进入并返回；reference 抛原 TypeError，FAILED 原样保留 | 1 / 1，符合这项故障留存检查的预期 | 22586 B / 324fd90b1d77e72e6263a74bb42c9181d14cbcc1925090e9980ed08faa75a163 |

两个外层诊断 driver 都以预声明的退出结果完成，未超时；原 launcher/owner 双层完整 stdout/stderr 均保留，stderr 都为空。完整菜单 owner 的计算区间为 393021722 ns；失败留存检查为 256830331 ns。时间只是该本地执行的观测，不作费用校准。

第二项不把失败当作数学通过：它验证新 owner 能在真实 candidate 已返回但资格 reference 抛错时，保存原始 prepared 数据类的全部七个字段、已完成 moments/root/embedding、已返回 GateResult、独立 reference 前缀，以及原首错。其 `qualification_returned` 仍为 null、qualifier 返回数仍为零、总状态仍 FAILED，retention_error 为 null。

## 保存数据的独立复核

`VERIFY_SAVED_LOCAL.py` 未导入候选、owner、gate 或参考器，也未调用 sqrt/isqrt/H。它只读取刚保存的原件；123/123 检查通过。内容包括两级退出与双流、九份源码 before/use/after/当前字节、解释器 before/after/当前字节、原资源约束、数据类完整字段与 returned_values 的精确相等、原 report 与独立 returned 全树的有理数同一性、10+1 个已保存原子序列的精确矩/G/旧 gap/严格判定重算、13 项原拒绝消息与失败首错。

独立 join：10162 B / ba64b44787fe15e53b8ddc75c3dd67486e65cf334aba04efdc7e3086ac970702。该保存数据复核不是另一次候选菜单。

## 资源与范围

原菜单、Work 256bit/8192op、risk root 中间位宽、CPU 10/15 秒、AS 256 MiB、单 CPU、nice≥15、FD64、CORE0、30 秒 owner alarm、45+5 秒 launcher、4 MiB RESULT、64 MiB FSIZE 与 256 MiB 空间门全部保留。实际两件 RESULT 都远低于原 4 MiB；没有据此宣称所有临时分配或未知 I/O 故障均可保全。新增 asdict 只展开固定七字段数据类，原有精确数值和完整 journal 字段没有删减。

原 native 首次失败的 H1、1245 B 首错/次错 stdout、0 B stderr、START、未找到 RESULT 等原件保持完整。没有原完整 RESULT，就不能声明原 after 源/解释器复核或原内存 journal 已恢复。此次本地检查只说明两处修复在所列真实标准库环境中完成原菜单并保住已测试的失败路径；将来的正常 native 运行需新身份，仍由 root 控制。
