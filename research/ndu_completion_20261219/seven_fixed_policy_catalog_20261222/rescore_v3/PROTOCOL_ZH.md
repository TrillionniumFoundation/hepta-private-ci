# 七份固定终点：同一当前数值环境的完整四指标重评分

## 固定问题与边界

本包仅补齐并统一已有七份固定权重的保存表。顺序为 initial_baseline、mean600、full_root600、raw_selected600、cv_n1_600、cv_n2_600、same_mu600。原 seed1103、18 参数初值、六个既有600步终点、1078训练context和真实512约束context都不变。不存在新训练、反向、优化器、随机抽样、checkpoint选择或外域数据访问。

既有五个旧arm的表确实没有 pixel，不能填零，也不能由质量反推。本次又显式包含 baseline 与 sameμ600，原因是已经观察到系统 libc/libm 的内容身份变化。七列全部在同一新epoch内重算；旧各轮原件、旧epoch和原负结果保持原样。两个库的差异不证明数值改变，更不证明任何结果改变的原因。

## 来源、原数值程序与输入

RESCORE_PLAN.json 固定25个NPZ的完整字节/SHA和精确绝对路径，共1827395字节。COLUMNS_CATALOG.json保持先前发表原文，旧“五点补分”措辞由本计划的七点明确取代。每个终点的18个参数在加载后必须与已核原结果的参数SHA逐项相同；原初始化必须是1103原始generator/actor，不能用STEP600替代。七模型的mean/scale/costs三个buffer相同，且每个模型只含原两个module、18个Parameter、3个buffer；无新增hook。评分前后再核参数/buffer和grad为空。

原 common.py、model.py、train.py、same_mu_contract.py、selected_metrics.py、full_metrics.py、training_shape.py、same_mu_support.py 全部沿用原字节。实际评分路径为 same_mu_support.full_score → full_metrics.full_metrics → 原 JointLowCost.tree。每个固定终点分17批，前16批64、末批54，完整1078行，不追加别的模型评分。full_score原no_grad保持，参数requires_grad布局也不改。默认mean-utility训练路径、已有checkpoint、所有旧门不改。

读取只消费源清单与25个固定NPZ及原sameμ16资格的RESULT/MANIFEST。两个额外旧manifest作为冻结来源文本加入：sameμ保存原initial/full/final/baseline和最终模型，raw保存原initial旧表和最终模型。caller对其成员pin及目录清单逐项接合。它不重新运行16资格，也不把旧资格当作本次当前epoch通过。

NPZ由有界ZipFile＋原始NPY头解析转为数组：唯一普通成员、CRC、版本、header上限、精确 <f4>/<f8>/<i8> 小端描述、严格 bool 的 fortran_order、tuple shape 与完整payload大小先核；按 F/C 布局 reshape，再显式 C-copy，与原 common.arrays 的 np.load(...)[name].copy() 逻辑值及最终C字节相容。不接显式strides，不pickle。累计256成员/16MiB解压帽。P/C的ID、x、target、label都逐字接合；C通过真实ID映射查P，另保留原前512训练prefix身份，不只比较位置或数量。

新增 rescore_layout_cases.py 只做四个固定内存格式案例：真实 C/F 两档与旧 np.load.copy 的同字正例；非bool flag、额外strides字段、payload长度不符三个指定拒绝。共5次有界decode、2次旧读取表达式（纯内存）、96字节参考copy，5个小archive共不超过8KiB。它们与25真实NPZ共享原解压账本，所有时限或非指定错误仍是首错。四例先于任何模型加载/评分，完整名称/部分费用/未开始项留在RESULT；不把它们称为新的科学资格。

v3另接五个固定module/预算案例：真实两alias接合；同类型非singleton拒绝；其他relative拒绝；没有__file__/__path__的模块只查静态字典、动态__getattr__零调用；超共享预算在更新/读取前拒绝。它们不读取payload文件、不形成模型。顺序固定为：全部helper/import → 四个布局例 → 五个module例 → 25输入解码及七模型加载 → 首个loaded-set快照 → 原七次完整评分 → 最后loaded-set快照。评分代码无新的显式import；若任何库内部惰性加载改变集合，完整首末相等门仍拒绝，不能隐去新模块。输出序列化在数值epoch核闭之后，不冒称kernel或后续任意执行也已认证。

## 当前数值环境

旧RUNTIME.json 14件的内容SHA与显式链接关系继续为硬门。旧metadata作为历史保留；本轮建立并保存当前metadata，两次必须相同，不伪称当前inode等于旧自然身份。新增两个固定实际系统库：

- libc.so.6：2190608字节，74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa。
- libm.so.6：1198376字节，9f9e1940647ef9b9fca3c1f683ca26757244faf8010232493d45b4cecbad3a08。

这些pin绑定a8becd69913d46c21fe02929fa9b39a091ab1e8f的完整当前profile和Root实际报告。caller先核原14件、两系统库以及定义Torch两虚拟别名的两个真实Python源，共18件，再导入既有数值库。全部数据解码与七模型加载完毕后，评分开始前建立实际sys.modules与/proc/self/maps的文件对象集合；每个文件完整SHA/元数据。评分后再核同一完整集合及文件字节，变化即失败。preflight已读18件在before只可凭metadata未变复用，after必须再次完整读取。

torch.classes 和 torch.ops 仅凭其真实定义模块与torch顶层的同一个singleton、精确类型、静态类/实例sentinel接合，登记virtual而不伪造文件。静态MRO/vars读取不调用动态__getattr__；其他相对__file__（包括伪标frozen/built-in）均拒绝。两定义源仍进入完整SHA集合。原LOADED_MODULES的1055去重文件只用于修正容量，不替代本轮完整枚举。

该范围是“实际加载的文件对象与显式核心文件”，不是旧703文件重新资格，也不是整个操作系统、kernel/vdso或任意未来模块的证明。内建/frozen/namespace模块如实登记；仅已知vdso/vsyscall允许匿名可执行映射，未知匿名可执行或deleted路径拒绝。允许根仅新source、原venv、/usr/lib、/usr/bin。集合/内容首次登记是当前epoch本身，不倒填历史文件身份；整个stage只有这一组before/after，不跨endpoint重设。

保留CPU F64、NumPy2.3.5、Torch2.14.0+cpu、两线程/一interop、deterministic与FE_TONEAREST；不得回滚/修改系统库或安装包。请求的-I/-S/-B及-X pycache_prefix必须完整保留，指定output/pycache本轮始终不存在。

## 输出与比较

成功24原件：每列P1078、C512、old_field_words各一份共21；baseline额外legacy_field_words一份；RESULT与MANIFEST两份。P/C八成员为id<i8>、metrics<f8>[N,4]、root_moment_eta5、quality、pixel、macs、utility、route_mass。metrics列顺序[M,−Q,pixel,MAC/18000]；route_mass宽5。C是相应P数组的真实ID索引逐字复制，不再forward。

对每个旧表已有的全部字段，保存完整旧/新u64字与普通F64差，记录变化元素/行、原始数组SHA及差的范围。baseline还比较旧postscore格式的相同初值表。缺失的旧pixel明确仍缺，不能由新值倒填到历史。所有输入旧ID必须等于真实P顺序。

normalized MAC沿原full_metrics的F64表达式原样保存。caller只核它与raw MAC各自范围，不用另一条NumPy除法强求bit相等，也不将其称为精确rawMAC/18000；后续精确消费者应分别报告该列和rawMAC有理比。F64差不是区间认证。新根M可由原表完整读取；本包不增加root log、有限列LP、混合策略或dispatcher。硬约束状态仍not_evaluated，原九门和物理q+评价不由本包取代。

## 费用与失败

完整成功119批/7546context、4877975872线性MAC、2414720叶exp、262699248原metric scalar ticks。原full_metrics逐批attempted/returned ledger直接保留，含部分失败，不把未返回操作抹成零；这些是明确算法计数，不声称全部硬件FLOP或训练过程外的每次库内运算。

H300秒/2GiB/CPU200；工作240秒，最后收尾280秒。named读取192次/32MiB；当前加载runtime保留2GiB总字节，wrapper明确改为12288读/3072open上限，两个snapshot每个最多1280文件、4096模块。每个Reader最多512次opens，最多6个分片；旧Reader的1024opens/8192calls/2GiB门逐字保持。ReaderBook只在旧obs计数增量前核共享实际请求预算，失败短读亦不能透支，maps四次各1MiB+1B也同账。最终精确核全分片计数加maps等于共享账；预测的每文件预约仍保留为更早准入，不代替逐请求硬门。8MiB总输出帽，其中64KiB留晚期失败记录，完整序列化字节回读。

首错、清理/晚期错误、未开始终点、已完成批次、旧字段差异和全部部分费用保留。任何来源/epoch/输出字节/末端时限失败均不能返回成功。Root仍须同时确认整数0 H、complete/durable/terminal、双EOF和完整输出清单；不能只读RESULT.passed。

## 发布与执行状态

source_v3 的五新Python与原入口literal差分仅为SOURCE ONLY，作者没有import/AST/模型/H或宿主写入。新目录create-only，旧源码、旧freeze和结果均不改。首稿 CORE_INDEX 042bf3af3beac3afcb42267fb065a52026941f19 与其 SOURCE_MANIFEST 9091a1ec72b44ca2457f4b72c38174a9f9f4c032 保留；未物化、未执行，布局delta及四例资格形成source_v2，但Root在执行前确认两个Torch相对sentinel与1055文件容量阻断，v2索引a2752bbd64c632c0b1f516cadc7353384379de67也保留未执行。本次source_v3只修这些运行边界并接五个窄例。Root核完整源码并正常发布后，才填写外部AUTH的source_review_complete和source_publication。模板的source_review_complete=false与publication=null故意不可派。该字段不声称运行库预检已发生；本次H在数值库导入前执行18件真实preflight，并保存not_started→started_in_this_H→complete_in_this_H，失败仍保留started状态及首错。25原件的实际读入也属于本H。只有Root运行一次固定请求；没有自动重试或新key回放。最终结果只支持该P1078/C512上同epoch的普通连续F64表，不是物理、外域或因果证据。
