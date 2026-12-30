# Fresh-gradient v1r1：FG-B01 / FG-B02 限定修复独立审阅

## 决定

**`ADMIT_CONDITIONAL_SOURCE_ONLY_FG_WIRE_REPAIR`。** 在本次精确冻结身份和原合法参数域内，已确认的两条 Fraction→JSON 阻断均由明确、可逆、字段限定的表示修复闭合；未发现本次差分新增的确定 must-fix。此结论是源码限定准入，不是 wire 已实际运行、producer/saved 实际通过或根执行授权。

原89d4仍为`HOLD_FG_B01_FG_B02`，完整报告和读本位于并列的 `ndu_root_exposure_fresh_gradient_peer_v1`。原源未派发；不得将其写成已发生的运行失败或在修版后追认通过。

| 本次对象 | bytes / SHA256 |
|---|---|
| MF | 204221 / `571b4bf5692c9f7e5607cdd211da75b6a5190d455a1fdedc5e6cda86d3401be5` |
| source ZIP | 13157862 / `e088338d74a1d9910da5dca73b8ddea0477c6a43c5123c666034f31a09a65511` |
| producer wire | 2710 / `6a94a28afa51d9b386356187c0e49abc922eec17701ed4a8a987e08b1b884210` |
| independent saved wire | 3700 / `83a1c539d226e22b5b9258d3bb392d39a237fee56d38917ec4c2500ed309a3fe` |
| ds_experiment | 13228 / `4da84e859860d8e5473f0d973b6ec06ad3beb10a972974a36c53975d04233cdc` |
| dsr_pipeline | 15364 / `ed203be6d0a1f7afc73dcbb00f2f8683d7c1d0cc8fcf5aec470f653604ef188d` |

完整源位置为 `repo_audit/ndu_root_exposure_fresh_gradient_v1r1/source_package`，delivery 为同根 `_delivery`。

## 1. 实际读过什么

全文读两个新 wire、修后的完整 `dsr_pipeline`、完整独立 `dsr_exposure`、producer/saved相关接线差分，以及全部旧Python的真实差分。回看唯一父 `reader_io.same`：只将JSON list/tuple投影等同，其他类型必须严格相同；float比较原词。因此它不会把 `True` 当 `1`、把 float 当 int，也不把 Fraction 字符串当 Fraction。

其余继承范围接原89d4报告，不假称在本修订中又独立证明整个科学实现。根另行数学/物理主审仍为独立入场条件。所有完整原文、每个变化文件、独立diff、18normal、源ZIP和元数据检查脚本均保存在本包。

本次只执行独立元数据脚本，**没有import或调用新wire、producer、reader、项目helper、数学、模型或native；H/Git/云调用均为0**。因此下文的可逆性是固定schema上的纸面证明，不是伪造运行测试。

## 2. 精确表示与拒绝域

producer `fg_result_wire.encode_record` 只接十字段的原root-exposure record。它重新按原输入合同核α、原source SHA、ROOT及U/TA/IV、μ=(1/2,1/2)、原作用域和空实际标志；四个α和两个μ必须严格为Fraction。只有这六个位置写成`{numerator,denominator}`，三个固定tuple位置由schema规定为list。其余原字段完整保留。新增外层恰为`schema`和`record`，单条wire另有16KiB纯元数据门。

合法输入的公分母是2的幂、16≤d≤2^20，每个α≥1/16且总和1。故约分后六个Fraction的分子/分母都是正整数、≤2^20，分母仍为2的幂，且gcd=1。μ的两个位置是唯一的(1,2)。这正落在独立decoder的有限域中；没有合法的零或负位置被不当拒绝。

saved `fgr_result_wire.pair` 使用`type(n) is int`和`type(d) is int`，明确拒绝bool、float、字符串；还拒绝零/负/超界值、非二进制分母与未约分对。`typed_record`逐键集、schema、4/2长度和固定动作列表校验后恢复tuple/Fraction，并把**完整恢复record**接到独立`dsr_exposure.expected_record(input)`。后者重新核原input、source SHA、α单纯形、固定μ与全部未资格化字段。

由最简正有理数整数对唯一性，以及schema指定的tuple位置，合法record的`decode(encode(r))=r`；不发生float舍入、类型模糊或字段丢失。错误μ、动作、source SHA、input、额外字段或未知schema即使六对整数各自合法，也会被完整expected-record等式拒绝。两wire互不导入，saved不导入producer编码器。

## 3. 两条阻断如何闭合

### FG-B01：producer文档边界

`source/ds_experiment.py`只新增导入并将独立RESULT的一个完整endpoint字段通过`fg_result_wire.endpoint`复制。`source/ds_endpoint.py`、`ds_exposure.py`及原typed endpoint/ACK均逐字不变。

编码器先浅复制endpoint，再浅复制record，替换的列表/整数对均为新对象；没有原位改写原input、typed record或endpoint。所有未转换字段仍保留原对象。标准JSON现在在该字段只见dict/list/str/int/bool/null，原无default writer无需放宽。

`ds.complete_dual_endpoint`仍是完整typed原endpoint。saved只对从JSON读回的endpoint建立临时恢复副本，再与独立完整typed endpoint比较，并保留同一精确ACK。解析后的RESULT本身没有被改写。

`ds.complete_loaded_result`保存本次相同的JSON-safe完整RESULT；原`same(ret.one('ds.complete_loaded_result'),result)`全结果等式原字保留。这与typed endpoint的独立等式是两个不同且完整的关系，不能彼此替代。本修版两者都在。

### FG-B02：独立reader自身输出

两个row bridge输出各调用独立`row_bridge`。它要求六个完整bridge字段，保留following_nonreset_laws、root_physical_branches、path_sequence、keep_live与未资格化标志，只编码此前已完整独立核验的`record`。

`record_wire`先核完整expected-record等式、严格tuple/Fraction类型，再为六个位置生成相同canonical整数对；每对又经过独立pair门核同。原following桥的其余五字段实际是整数/布尔/null，已经是JSON原生类型。故两个reader输出均不再泄漏Fraction，且没有删掉物理路径/来源字段或重算任何模型、梯度、风险根。

## 4. 差分与正式控制闭包

独立检查共8194项元数据关系通过，完整记录在`STATIC_DELTA_CHECKS.json`。这些是范围证据，不替代上述语义判断：

- 全1059源成员/1058payload逐字匹配MF与sourceZIP，CRC/EOF完整，351 Python只作AST。
- 父998payload中949原字、49改件有完整精确前像；349个原Python撤销两种明确identity替换、两处接线及一处报错文案修订后，逐字等于89d4。仅新增两个wire模块。
- 原2b573数学父82件全部原字；固定α/μ/policy、物理/codec/VJP/JVP/有限计数与全部资源数值不变。普通JSON writer、原record构造和expected-record也原字保持。
- 其他变化是新v1r1 namespace/profile、当前清单与文稿；saved metadata报错的six→seven只纠正文案，七旗门集合不变。
- 全18个normal使用新key；源template未来MF空位只填当前MF。除了明确namespace/cwd与源/输入绑定，CPU/memory/timeout等数值与原版一致。
- gzip3382768 B完整解压到sourceZIP；八片为524288×6、237040、0 B，每个stdin≤1MiB。stage和install各自原argv形态保持。
- 新layout在installer、source、control、saved四处相等；完整delivery54成员逐字/CRC/EOF通过。actual/root approval仍null，根flags未填true。

本地核验器首次错误地要求COPY的cwd不变，后按新namespace的精确映射修正，数值资源仍严格比较；原核验器和更正在`reviewer_corrections/`。这不是候选缺陷，也没有改候选文件。

## 5. 准入边界

FG-B01和FG-B02在本次静态合法域内关闭；不需要继续放宽JSON或改数学来解决这两项问题。原89d4完整HOLD报告保持不变。

没有资格化新primitive误差，也没有把条件于hard quality的梯度升级为hard codec导数；无训练、proposal、adoption或全局最优性结论。8GiB AS、14400+1800秒及分片容量仍是有限拒绝合同，不保证可完成。根仍须对本次source/current resources/私有505/外部B-F-prep/env/native/target law与随后两个actual分别入场；本peer不代签。

若根另做有限wire实际资格，应同时保留canonical整数对、bool/int拒绝、两typed桥与whole-result等式的实返，不能用只测json.dumps成功替代完整关系。本次没有这项执行，也不依赖假定它已经发生。
