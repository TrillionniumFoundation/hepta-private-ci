# H36 I/S P256 独立审阅：容量文字 V2 差分与当前结论

审阅者 general_ndu_solver；作者 restart_ledger。
**当前结论：PASS_SOURCE_WITH_DECLARED_SCOPE。无剩余 must-fix。**
本结论连同 INDEPENDENT_SOURCE_REVIEW_V1_ZH.md 的36项完整源码/数学审阅使用；原C01及原91件保留，不把V1错误说明改写成从未出现。
接受对象为只读、条件性完整 frozen-family 估值源码；没有执行候选、普通测试或真实owner。

## 1. 精确版本

- V1包：7686fdf2c3e5b47635771558c0608e506341f467。
- V2文稿包：a0fb7a73cc3b3f2bf14faedb8f2163214840c7fa，1240014 B，SHA256 146270c44a971056dd98b0da2266e6a0e1166af12ad7bf584a92c6c9a02c4ad1。
- V2 map：041f38ef93c1430952aa2c600dfaae2d850ba7a3；freeze：5a46021ac19d6e839cad9714f434df3b1006b2ae。
- 活动合同：5616cc1bbd948a80562cbee0495951c3df464aff，11177 B、173行。
- 活动容量：68ea2024176d91882e6b17d63fc320a798e7a04f。
- finding及闭合：b8366c2763cbb3149c2d7a06d7e65e8065045508。
- 精确文字delta：5301f4e62298a32cbf4afa3ae0c76a77df59f4fe。

V2新增5件控制/文稿；旧91件逐字不变。11份生产/测试源、10 runtime的generation、普通7调用表、所有resource/call帽均原样。
新source generation仍为 dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567。
原method777ef85ea476f0533667fba09986ffe4d3b34a23不改；此变更只澄清容量说明。

## 2. C01的源码事实与修复闭合

原V1把两个Work snapshot都写成单独≤65536B，并提及末snapshot编码门。
实际common.entry只对work_before调用encode(...,65536)；numerics.finish把work_after放入完整evidence，再执行524288B整件门。
这是一项必须纠正的证明/合同文字错误。并非已经观察到运行失败，也不是新solver数学反例。

V2准确写明work_after_standalone_hard_cap=null，保持whole_evidence_hard_cap=524288。
after≤81920B是固定成功、隔离单线程路径的静态后界，不能宣称已有源码单件80KiB gate，不能推广到任意被覆写的caller Work。

## 3. 独立纸面验证新增后界

enclose_policy从entry到finish只新增/更新10个h36_p256前缀ASCII by_kind键：
original_profile、policy_type、policy_header、policy_step、exact_terminal、exact_slot_fee、slot_record、original_tree_slot、whole_policy_bytes、policy_return。
计费成功的by_kind值受units≤100M约束；原始其他键及字符串不变。

_observe仅新增/更新1个fixed与6个elementary计数键。
一次原inverse最多1次左端h加2*128次点逆h；每次非零h最多128个log系列项。
36槽最多36*(1+2*128)*128=1184256个log项；其他6库计数的增量也被此界覆盖。
初始各值<2^63，因此加上这些有限增量后<2^64，最多20个十进制字符；没有把累计库计数清零。
成功路径secondary_types不增加。reserved_units、attempted_units、metered_entries、elapsed_ns只有4个标量发生有限增长，分别用含符号20字符安全包围。

每个新增或修改键按128字符ASCII键、引号/分隔符与20字符值，保守增量≤152B。
17*152+4*20=2664B，所以after≤65536+2664=68200<81920B。
初始键若有Unicode转义，已计入entry原canonical65536B gate，不能在新增量中再假定其从ASCII变成Unicode。
普通的Work.check/take/snapshot和固定成功路径是此前提；对任意恶意覆写方法没有这个证明。

36*4096+65536+81920=294912B；固定header小于4096B，因此单路径完整evidence<524288B。
总23件8126464B、24件/8MiB门、顶层5184/5200步与新reserve70126082全部不变。
源码依然可能因预算/clock/原库门/完整编码门失败，所有既有失败前缀语义不变。

## 4. 完整身份与差分

独立按真实UTF8重算96件bytes/SHA256/Git blob/行数，并核96条map、原90与新95条freeze。
旧91件在新包逐字匹配；I/S58与另取原packet的真实路径/正文匹配。
11新增源码patch从空文件重建，2个fork共5hunks重建；selection仅6删6增，observer仅5删8增。
活动文稿按3个唯一replace锚+1个append重建，与新Git正文完全一致。
10新runtime+6numeric的canonical manifest为2210B，生成摘要精确匹配；
旧quality8的997B manifest及旧basis26的3332B manifest也分别重建命中原generation。
5份新增文稿/控制件各自Git独立读回与完整包一致。
全部616项身份/文字检查通过；自动检查仅JSON/文本/UTF8/hash，不是AST或科学执行。

## 5. 最终范围与实际下一步

本包闭合了：原I/S冻结目标下、同一真实READY owner快照绑定、每个合法首动作一个完整成功续行、逐实际时隙原M4求值，以及完整family上下界与所选策略证据。
它仍是只读估值入口。新选择没有接入原controller的dispatch/commit生命周期，旧step仍按旧计划执行，execution_permission保持DENY_ALL。
family gap不能变成全政策最优差；旧binary64计划值未被冒称P256；自然质量、失败law和host全成本没有变成已知0。
原private ROG存在/ack、历史UNKNOWN和实际READY owner是否可建立均未在本审阅中观察或改变。
ROOT报告已经读取的两个历史证据也不等于当前owner可恢复；本peer没有访问它们或据此授权重放。
质量JSON包含私有target/output，保留范围仍须遵循原私有授权，源码审阅不授权公开这些样本。

普通7的源码计划仍是12次enclose、3返回/9拒绝、7次horizon1加1次原horizon2、9 backup/inverse和18 risk/probability。
原horizon2是组合一致性基线，不是独立数值oracle。普通7尚未执行，且即使通过也不等同高层实际owner/family运行通过。
由ROOT单独决定具体执行门；Runtime继续是唯一科学执行者与ref writer。

本peer实际新增：Python AST 0、import 0、fixture 0、candidate 0、reference 0、ordinary 0、模型/native 0、provider 0、ref写入0。
