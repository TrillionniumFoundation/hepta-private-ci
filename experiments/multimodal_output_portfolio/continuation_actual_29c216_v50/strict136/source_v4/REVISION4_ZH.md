# strict136 R4：实际事件字字段名的最小修订

## 实际失败与定位

R3 job `1a2beb1629f-49c7-d652` 实际 exit1，6.815413525007898 秒。原 stdout receipt 指明 `mapping.row0.event0.complete_original_words`；归档 20,286,086 B / `1aa6d2ebfce100d541629beed66a9dcf8a3374af84773ff5b981c6f4a9d7b027`，16 成员、closing_errors 为空。这里只有根已取的小原件/完整正常封套，不称再次完整读回该失败归档。

独立逐字读取原 literal58 mapper（本包 references/source__literal58.py.original.txt）和 sr_mapping：前者的八个 event 一直是 rho_f64_le / kappa_f64_le / amplitude_f64_le；后者正确取出原 F64 字，却错误用 rho / kappa / amplitude 作 expected 的键。实际 f3148 input domain 也明确要求 *_f64_le。真实输入没有改错，数学实验与原 mapper 都不需改。

唯一行为差分是 expected 推导式 `k` 改成 `k+'_f64_le'`。同一个 `e == expected` 完整相等门原样保留，其余字段、合取、调用顺序和失败行为无改动。没有忽略键、合成词、修改目标、替换 source pin 或绕过任何来源门。

## 剩余 pre-math 接口一次核对

从成功联合归档原1024-member 保存件取得 generated input/map、原 callback token 71项和实际保存 JSON/CAS 元数据。标准库只解容器/字符串/F64字节并作 exact hash/结构比较，没有导入或调用 Selected、GraphView、mapper、Traces、audit_tree、原数学模块。已实际核115项：

- 八 event 的全部键、coefficients、raw weights、increments、原 H event logs；旧键期待八处均 false，修后既定键八处均 true。
- 八次调用的四标签、两个 callback phase、actual row/root/action、两个 child node 与 gross atoms、内外两类费用、400状态词、完整 conditioning、原 step/child/fee/feature 字与顺序。
- 每事件四个 H 列原 event-log / probability-plus / eta / normalized 字段，共32组。
- 完整13字段新问题 binding、comparison family、root review、source-before 与两个 packet 顺序。它们与原字一致，无第二处已确定接口差异。

详细 readset、每项布尔和原 expected/actual 在 revision4/diagnosis；容器投影只是定位字段，没有重复 typed alias 审计。R3 已实际走完原156图；R4仍会从头执行全部原门，不能把这115项元数据比较填成未来 R4 PASS。

静读剩余 sr_tree / sr_trace / sr_words 与原 evaluate/math_cells 接口。136 ACK/请求/返回、48 CE/8 C0/6 contexts、1561 primitive 外层保存关系和最终区间算法全原字继承；其未来独立执行仍由根承担。128项级数累计、194步多项式/二分判号和288027全部算术不在本消费者独立重算范围，这个限制不变。

## 身份、原件与有限资源

新 remote `ndu-samepoint58-Q192-readback-29c21622-v4`，output `first_saved_v4`，key/schema 明确 v4。原成功 producer 82bccdbe、原58b6 point、原 f3148 数学核、实际20,106,016 B whole ZIP与六份输入原件均保持同一身份。旧v3源码/清单/ZIP/失败保留；本包收其原MF/HANDOFF/immutable清单，既有完整v3 ZIP不在新源包中重复嵌入，不冒称新造的旧原件。

原 work600 + closing120，绝对720秒，CPU240/300、AS1.5GiB、normal780秒/2GiB、64MiB读回ZIP、128源成员/2MiB source installer caps 不变。新增内容只有修订与既有原件元数据；实际大小以 SOURCE_COMPLETE_READBACK 为准。source installer 与 reader 未来 actual 均 null。0 新科学/H/refs。
