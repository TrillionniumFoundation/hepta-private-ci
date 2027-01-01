# Bank thin caller V1：投影计数与原件范围
SOURCE_ONLY_STATIC_FINDINGS；没有 AST/import/构图/solver/fixture/测试/模型/owner/H/provider/ref 执行。
导出器17f71c69bd7387f25ae2c32e77892b9b8060de4d，保留器44bff629601abb76f433ceca4ded37fd59dc6264；完整包a9515eb5582a038a4ff3372ff7cb32e758818983；父425包956b482c479743d0f86153743b9eaef4cce1c6c5。

## 500000访问门：正常完整返回的静态反证
Export.project先计nodes，再识别标量/bytes/seen；原Interval首次访问本体及两端点共3次，后续身份引用仍1次。
下表仅依赖正常完整图的必需可达字段，不执行原代码，也不假设它在时间内实际返回。

|部分|计数|调用下界|
|---|---|---:|
|query_values|45812个新Interval×3|137436|
|最终Action|10259×16|164144|
|NodeValue|2415非终×9+63终×7|22176|
|原Edge|7844×7|54908|
|原/编译Node|2478×15+2478×11|64428|
|query_indices|2478个八字段dict×17|42126|
|compact_validated_prefix|2478三整数tuple×4|9912|
|Envelope.complete_policy|2478四字段tuple×5|12390|
|family.ids|2478组键值引用+容器|4957|
|shared_fee_prefix|10322个已有Interval引用|10322|
|合计|其它trace、原件、表、诊断和多数容器本体未计|522799|

前八项已507520>500000。Action16=本体1+五标量5+fee引用1+三个不同Interval各3。
Edge7=本体1+三标量3+新fee Interval3。
原Node15=本体1+四标量4+progress tuple及四标量5+edges容器1+terminal None1+wait_fee Interval3。
编译Node11=本体1+四标量4+共享progress1+共享edges1+新terminal Interval3+共享wait_fee1。
非终NodeValue9=本体1+四标量/bytes4+独立value Interval3+actions容器1；终NodeValue的value已在编译Node展开，故7。
共享对象若先从另一处出现，只移动首次端点或progress成员成本，不减少总和。f.rational/f.intersect/table query均真正新建Interval，数值相等不作身份合并。
45812=7844 service+37968逐剩余WAIT；本次slot0/tail_mode=false，没有额外current TAIL请求。
本反证针对继续generic展开这些字段的方案；真实范围引用可以改变访问数，须据新writer重推。

## 8192 alias门：独立反证
records.query_originals成功后保留query_encoding_prefix，含45812项66B bytes。
每项generic project都会Retainer.add；即使原字相等并命中cache，add仍追加alias。故仅此列表就超过8192门。
同序完整原字已在point.1.query_bounds.bin；可用整组offset0/count/stride66并逐字核，不应逐pair建立数万条alias。

## 现有原件的字段覆盖
以下是本次Journal原name，不是新文件系统路径；只能引用实际已生成、保留并核过的原字。

|对象/字段|原件|完整对应|
|---|---|---|
|原Node结构/Edge轴|prepared.json|topology保留index/layer/progress/terminal_ticks/wait_ticks及每条action/child/fee_ticks；原terminal=None|
|全部WAIT/service fee|shared_table.fees.bin|每node WAIT后跟原service顺序；10322个pair，每pair两个有号大端33B整数|
|编译terminal_ticks|point.1.terminal.json|ordered_terminal_ticks、完整mask/selector/scope|
|编译terminal Interval/NodeValue|point.1.numeric.bin|value pair66、terminal pair66、selected1、policy_version32、policy_length2、完整policy原字，随后各action三pair共198B|
|单policy_raw|numeric.bin子范围|offset=node_start+167；next=node_start+167+policy_length+198*action_count；逐字核原policy_raw|
|最终Action|同numeric.bin+prepared/fees|三个变化pair原字；label/child/fee_ticks/fee沿已验证axis；child_version取本次child；service wait_slots0，TAIL为36-layer|
|query_values/encoding_prefix|point.1.query_bounds.bin|完整同序66B pair，整组范围而非数万alias|
|query_indices|point.1.query_index.json|kind/node/slot/first/services/waits；仅成功行可从这些字段重核stop=first+services+waits、complete=true|
|compact_validated_prefix|同numeric布局+axis|原(index,action_count,cumulative_size)重核|
|complete_policy|同numeric.bin|全部index/selected/policy_raw/version仍可恢复|
|current TAIL|point.1.result.json及query_index kind1|current_tail_action/current_policy_raw真实slot；本次为空不能泛化删除此字段|

## 修复边界
引用保留实际原件identity、完整原字、offset/length或stride/count、对应axis与字段；不只留SHA，不用名称或hash替代字段核对。
尚未生成的原件不能被引用。失败compact_pending.buffer只保留实际valid_bytes前缀，附expected_bytes/current/raw和有效长度；未写容量不是有效输出。
numeric/query尚未生成时，已有typed prefix需有界聚合诊断序列化，标明是新留存表示；不重算科学，不补缺字段，不伪称原owner序列化。
未完成query_index不得伪造stop/complete；原pending/current/local_returned/outer_completed/primary/计量保留实际值。
不改425源、不增科学调用、不提1024/500000/8192/bytes门；新writer给有限计数并保留V1历史。

## 精确源码依据
- topology 84d7f40ff603ed36fc3da7102a0247d9358798f8；terminals 6eed7503c55f258cde5037ea5dc880faf11d307c。
- full graph contract e1f3d68901b865b673c3925ce8ad74c92151f07b；numeric f4a7754d89b7255ee8ec4d3dd38e825f26da0958。
- table numeric ca02556a8231a76c04d820c29230179e589a0815；query 6f936303083d11dded453d30d78704cfa7edd92a。
- table records ab7a05d308feca62b89f058f7c3cf72dd2a74d4b；compact 444789360c51400e7a51636bfe9285a9004c1924。
- point originals 2c76f2e6f56b33647402b6da8cb6fc53baf9d0d1；Bank envelope b86b093cc3cc1605c09526b9ac645418ebc8b474。
- Bank family 03beacdbe4861f32701f999e3d0f92aa3a4b389e；原Interval 9342a2ba7e4b160cb9df1cb1219db237bdb73b94。
