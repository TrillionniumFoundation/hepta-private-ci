# 同目标 H36 权重族共享 N32 表：最小实现设计 V1

状态：SOURCE_ONLY / PREIMPLEMENTATION。已全文读取两方必要生产源码和容量合同；0 AST/import/fixture/solver/test/provider/ref。
本文先冻结接口、数学接缝、无损原件格式及待源码兑现的预算；不把设计数字写成实现已接受或实际观测。

## 1. 固定来源与不变部分

权重族完整167包：2e54921a7a4b09a851fb4337feb500dee98d1261；9生产generation=f04ab03db297ebb83ae5eff4c384895d00f7f0c1f811204510c8b220ae30131c。
N32完整167包：d8ed70a6093fe2e5bbcd1fc6ef8e04f916e675af；11生产generation=849d9e9691fed064e058b58eb83137d70aecf73ec468c4c51a9a1b73f25e3cf6。
共同原source129=f81fa6baca4288e7707be115bb09089b935d0cda；两包同路径129原文、字段完全相同，总1,556,435B。
关键原件：family2d4c6f3360ba0121dbcd7716c63414371ddd6464，terminal6eed7503c55f258cde5037ea5dc880faf11d307c，
point a2d1012c76090ee107b32de64db9b5d7f8f9b8bf，cover8933b9e6f8390d8672b17cd52d2840c67504a24d；
table grid ac47193362755da49167648580f8f2ab6ee8e04b，h1 7804420984f9abf967b232685e352f728d468980，
numeric ca02556a8231a76c04d820c29230179e589a0815，query6f936303083d11dded453d30d78704cfa7edd92a。
旧两个namespace、构造器、表/参数、ordinary、controller、decoder和owner均不修改。新namespace拟为h36_weight_table_v1。

## 2. 最小 API 与名义接线

prepare_shared_table(family, *, expected_family_digest, work, trace) -> SharedTableSession
evaluate_point(session, weights, *, expected_session_digest, work, trace) -> 原PointEvidence
sample_cell(session, state, index, weights, *, work, trace) -> 原CoverState

prepare_recorded_family、new_cover、split_cell、prune_cell直接复用旧已冻结函数；旧默认sample_cell仍使用旧仿射求值。
SharedTableSession私有构造，只接受原require_family通过的PreparedFamily和同一Work；公共API没有Grid/N参数、没有外部点值入口。
新point只在完整内部求值及全部返回门后用冻结contract._issue构造原PointEvidence，各数学字段满足原合同。
numeric_record使用显式新schema的原件布局manifest；不承诺旧JSON专用reader可忽略schema。旧cover只消费已有数学字段及同family名义门。
新sample_cell薄接冻结_event/_cell/_upper/_commit和原require_cover；其内部只能调用新的evaluate_point。旧状态头的最后提交语义不变。
这样可保持原paid face、MAX_POINTS=4累计attempt、32cells/64cover事件与已有版本链，且不把新点注入无约束caller缓存。

## 3. 一次构建、同一账和完整版本

共享入口首先执行原98,304 entry，完整require_family与expected digest门，检查原limit/deadline_ns/started_ns三元组。
首个原h1之前在同family.journal保留固定名称shared_table.intent.json；同名存在即拒绝再次构建。
intent已加入Journal后即使末检查失败也保留。intent完成之前没有h1；若更早的准入/预算失败，不能报告已试建。
从intent到Grid形成任意失败，不清名字、不退款、不替换表；caller trace保留完整h1 attempted/returned/primary/secondary。
构表固定N32，原grid.build_grid实际尝试33结点，沿原_atomic、200064预留、完整Problem/Solution及真实counter delta。
原table Meter和原weight Meter作为两个有限trace共享同一Work；分别的entry/step费用都计入，不复制或重置Work、clock或library counter。
Session原字冻结family.digest、原binding全文及其摘要、同Work三元组、两父packet/generation、当前profile、完整h1/table/共同fee原件身份和新backend版本。
原binding中的source_generation等仍是外部记录声明，不能冒充新程序文件验证。Runtime绑定冻结源；本算术入口不新读运行文件或认证owner。
每点验证session身份、expected session digest、同family/Work/版本、原profile；沿同family Journal先消费原point attempt。
每点before/after原library计数应相等：构表33次真实h1仅出现一次，后续point不调用solve/inverse/sqrt/log。
其他已付工作和更早的点不清除；失败point保留其已消费attempt和原件。仅单线程内的原对象使用合同，无跨进程或恶意反射安全声明。

## 4. 为什么同表适用于所有合法 w

原Gram与目标固定，w只改变terminal_masks/compile_terminals的终值；law、原费用、真实slot、rho/lambda/beta及h/g均不随w变化。
每点先完成原权重/paid/epsilon/整数门、一次floor、全2478终值完整[-4,0]门；原费用已在family准备时完整通过[0,1/32]门。
所有rhs属于同D=[-129/32,0]，所以同一内部Grid可对所有合法w使用；表只是确定性有向数值包围，不新增置信或抽样事件。
新point直接调用冻结N32 numeric.sweep，不先跑一遍旧affine sweep。其service与TAIL内部保留同child政策的affine交集。
当前TAIL另按binding.slot逐剩余真实WAIT，不按sum(progress)重新开放动作。完整_path沿原point helper验证全部36-slot槽与每个child政策版本。
每点terminal原字加入session/table/source-version引用，point_digest由这份完整原字产生；所有policy.version沿该点scope，不能拼接不同w政策。

Grid实际eta_raw<=2^128、max_jump<step和曲率E门保持。每点tick数值宽度仍满足
  width_tick <= 1 + 36*(eta_raw+E+3)
（raw P256单位）；这一界对同表所有合法w统一，且要求实际返回的整条图/门完成。
原一次floor只加Cn/T：raw lower=tick lower；raw upper=min(0,tick upper+ceil(Cn_hi/T))。
因此raw点宽<=上述tick宽+ceil(Cn_hi/T)；新点保留两项并对实际结果检查，不把单点gap说成联合权重域gap。
覆盖仍严格使用u_tick+Cn/T+(7/10)Cn*r。表/数值误差已在u_tick里，不重复加第二份；真实raw下界由同w完整tick政策取得。
同目标、费用、合法动作族、目标可见性和物理输出银行义务均继承原合同；PreparedFamily或Session都不提供owner许可。

## 5. 不丢字段的原件布局

共同prepared.json已保留全部有序node/progress/layer、原base terminal ticks、WAIT fee ticks和有序service(action,child,fee ticks)。
另外一次保存shared_fee_words.bin：每node先WAIT pair，再按原序service pair，每端有号大端33B。
共10,322对，精确681,252B。保存时核原Interval/int/域、完整轴和数量；新格式header绑定prepared摘要及顺序。
这份真实P256 fee原字不从浮点重建；它与topology共同供各点引用。

每点numeric.bin按node升序。每node头：
  value两个端点66B；terminal两个端点66B；selected1B（255仅代表None）；
  policy_version原32字节；policy_raw长度2B；完整policy_raw<=512B。
固定头167B，含最大policy为679B。随后是该节点原序action的raw_lower/raw_upper/value三pair，共198B/action。
全部2478node/10259action上界=679*2478+198*10259=3,713,844B，单件门4MiB。
不重复保存的action label/child/fee_ticks/fee pair来自上面绑定的共同真实轴；TAIL的None/剩余槽由节点层数确定。
写入前必须逐项相等核验，child_version必须精确等于所指本点child已保存的policy_version，TAIL必须为None。
这属于对重复字段的有向引用，没有舍入或丢值。node id也先核==有序位置；完整policy raw及其版本原字都保存。
所有P256字段先严格int/位宽/有号域门，才to_bytes；0、负值和None不能混淆。复核reader由固定语法重组原字段，无solver/数值重算。

每点另外保留原terminal.json、原N32全query_bounds.bin、原query_index.json、完整a-/a+/q-/q+及74行P/S tables.json、布局numeric.json和result.json。
query编码沿现N32原函数，所有45,848返回上界继续保存；late query的rhs/单元/余数/局部返回仍在原trace。
numeric.json含所有原件名字/长度/摘要、完整schema/顺序和同point/session轴。旧PointEvidence.numeric_record指向此明确版本manifest。
current TAIL独立动作的raw三pair及原current policy/path也进入result，不用进度图自由动作替代。
每个body在构造前对已存在原对象/字节做有界计数；编码/不可变复制和Journal实际hash分别收费，不按压缩率猜大小。
partial body、当前node/action/offset、已返prefix和last local value在最后checkpoint前写trace；失败不补空成功文件。

## 6. 可兑现的预算边界

共享prepare附加上界10,858,893，其中真实h1部分7,478,976；原family准备仍<=11,270,116。
每点上界32,334,784，包含独立table Meter entry、全部query/原affine/终值/完整路径、逐字段核验与二进制/JSON/实际hash。
完整新预算表见DESIGN_WORK_AND_CAPACITY_V1.json。它保守地把binary构造与不可变复制计2倍字节、Journal hash再计1倍。
一次原family准备+一次共享表+两个完整point+new_cover/两次sample的3次原cover开销
  <=88,174,833 <100,000,000，fresh余量11,825,167。
若有两个不同合法w，可以覆盖这两个完整点；paid face只有单点时当然不能声称存在不同w。
这仍以源/域/原件/绝对deadline等门通过为条件，不保证墙钟完成；旧消耗不能忽略。三点最坏上界119,133,361，故不声称三个或四个必成。
point attempt仍总4且与旧点共用，cover总64仍含失败；达到预算即保留旧覆盖状态和未处理upper。

Journal新最大布局：原family6件+共享5件+4point各7件+64cover=103件。
分项cap合计45,776,896B<原64MiB，103<原128件；最大numeric单件4MiB、query3MiB，其余原件帽明确保留。
每点numeric_record的新manifest16KiB；result262144B内保留原入口snapshot、after保守131072B、32KiB完整path、16KiB目录和8KiB其他字段。
入口snapshot仍有原65536门；after不是新65536单件门。有限新增by_kind键应在最终源逐个计算，不能把未证明估计写成保证。
二进制布局减少原12MiB JSON的编码/留存预留，但新增table/query实际费用完整承担；不报告zero cost。

## 7. 实施和普通源边界

拟6个小模块：contract/session/point/compact/cover/__init__；复用原两个Meter，不复制solver、topology、terminal/Gram或owner。
每个逻辑审阅组<500L；源码后逐项重新核预算、counter和所有before/after原件，不把本设计当源接受。
普通源需覆盖：一次内部构表、多w重用而h1数不增、错family/Work/expected session、全字段无损重组、
负值与None、真实TAIL、同point child政策、预算首错、late编码/返回前缀、旧默认point仍为affine。
具体固定调用数随源冻结列清；不另写runner、不改既有监督墙钟门或以长时间重复调用补覆盖，也不声称普通通过等于真实owner/银行运行。
两父共同129只存一份并给origin映射；非共享原件原字保留。现两包无损合并原字为2,314,622B，新源尚未加入，旧2MiB输入帽不能直接宣称足够。
未来ordinary运输必须按完整新布局另核具体输入/展开/收取帽；当前不BUILD或放宽任何实际协议。
