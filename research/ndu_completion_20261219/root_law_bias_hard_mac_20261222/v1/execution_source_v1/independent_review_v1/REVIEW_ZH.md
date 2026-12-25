# Hard-MAC S3 跨模块独立静态审阅

## 结论与固定范围

对本次指定的保存检查器、执行入口、assembly 和有限资格源码，未发现确定的阻断性字段、shape、库存或控制流错误。
这是只读静态结论；没有导入候选、读取训练/NPZ数组、运行资格、模型、LP、exp/log、Owner 或新 H process，也没有 Git/云端动作。
候选根为 `/home/qian-qi/.cache/ndu-root-law-bias-hard-mac-execution-source-282018167c22-v1/s3_review_v1`，MANIFEST SHA256 为 `a9d6dc3f2a6ae94f64bbc7504c355e3276f6660e28c928aa9478e7fd1bb0180f`。
实际读取的28件候选均与该清单的 bytes/SHA256 相符；另读12件继承源和5件 S2 producer/schema，逐件身份见 READ_IDENTITIES.json。
继承源绑定旧74件 SOURCE_FREEZE `22805aee351a55305e2a3062e217d559407fc3729facfd81a16ee21a9c3fd225`；没有把局部阅读扩称为重新审阅全部旧闭包。
根代理另审数学、候选构造和接受证明；此处对相邻科学文件只审执行/记录接口及必要的有限恒等式。

## S2 先决与装配

assemble_s3.py 要求3份 CERTIFICATE、24份 CANDIDATE、真实方向发布收据及父结果；缺失时不能生成可运行的完整装配。
方向收据要求 child/parent/H/normal-ref 的实际整数0、complete/durable/confirmed、双EOF、ECHILD、content/blob一致及精确父结果身份。
load_tables 还要求父 phase=directions、passed、无 first_error、无 timeout、before=after、3种子/24槽/3证书/父 new_LP_solves=0 和完整保存IO。
这些字段已逐项对照 preparation_review_v2 的 preparation_once/preparation_child/saved_directions/saved_streams；producer 的键名和嵌套层级可对应。
S3 还将收据中的 source_publication/source_freeze 与 S2 父 before.source 绑定，并重构每个保存候选的全部字段。
未读取或背书本轮真实 S2 数值、终态或最终方向收据；其实际存在和通过仍由正常装配/发布/启动门验证，不能由本审阅补填。
assembly 仅复制原源、当前变化源和已完成证据并解析 AST；新 runtime metadata/freeze/publication 是后续独立步骤。

## 数组、trace 与实际 MAC

父检查器要求完整64个NPY成员名库存，每卷读取18个必要成员；先核整archive SHA，再核选定成员CRC、NPY header、dtype、shape与完整EOF。
input_index/ids/counts/leaf_MAC 为精确 <i8，reward 为 <f8；32行一卷、每端320叶、六个计数family合计141节点。
每个计数槽为非布尔整数，范围0..Q，节点和为Q；actor_1禁用T、actor_2禁用I的槽必须为0。
数组计数字逐节点等于保存trace，节点不得重复或缺失；固定leaf_MAC列表和两端实际 expected.macs 差再与整数I→IT恒等式相等。
恒等式使用完整10个前缀，未把逐步期望路径MAC与全端点枚举/角色copy/父检查CPU混成同一费用。
reward按有限F64字构造每pair的缓存键并集，±0合并、subnormal保留；动态 new_reward_exp_keys 来自全部保存数组而非硬写常数。
父检查器不重求概率律、reward、exp/log或模型；其覆盖是保存数组/trace/计数/键及算术记录的一致性，不能宣称独立重新评分。

## 选择、失败与全量成本

3种子×8步仍按k优先、种子升序执行；每候选从同一原bias出发，首个实际接受后跳过该种子的后继槽。
零LP方向单列 no_positive_reference_direction；未合格、已接受后跳过、实际拒绝和未完成保持不同状态。
每次物理工作前先保存并 fsync/close RESERVATION，再保存保留事件；Work.observe 在写同一实际trace前记录已发生工作。
完整trial要求10见证、1024端点、512pair、16卷、2069角色赋值；全部负行、五个实际接受门和所有尝试保留。
Search.fail 要求结构化首错；未恢复、未关闭证据、资源或IO失败不能变成完整试验，不能自动重试或报告 all_rejected。
保存父检查独立重建schedule/事件/角色序列、候选字、全部负计数、三原科学门、Armijo门和MAC非增门。
零trial与最多24trial分别走同一显式动态库存：science为8+41N文件、1+17N流、1+524N记录；完整outer另加10件。
proof registry拒绝未知字段，固定proof按N倍核对，奖励exp键为已保存并集的动态值；新reverse=0与上游4608单列。

## IO、Owner 与最终通过条件

当前合同明确总输出4GiB、内存2GiB、起始空闲6GiB/保留256MiB；不是早期1GiB输出合同。
child使用4GiB减32MiB；父数组证据raw上限16MiB，最终outer再次核总字节。最多24试验是上限，不保证资源足够完成全部24。
单文件128MiB、JSON行16MiB、流raw128MiB、数组payload64MiB保持；超限或写失败留partial并使run失败，不自动删减证据以通过。
Owner为原字节 a242cbb…；实际child wait、adopted drain和ECHILD/observed=[]、无IO错误、首末source/runtime/input相同、保存记录闭合共同决定通过。
collect_once 的 finally 分别尝试group清理、真实wait、adopted收尾；journal写失败先锁存，不阻断这些清理步骤。
run_once保留首个异常并追加后继错误；trial的原错误与cleanup_errors分列，原完整角色/数组/绑定恢复门仍在。
科学结果里的IO/elapsed是末次结果写前快照；最终outer另计包含RESULT/MANIFEST写入与hash库存的总字节/时间，H终态仍须独立真实获取。
沿用Owner的5秒字段是等待/drain语义，未将其解释为新增TERM grace；本次也没有执行Owner来证明现场行为。

## 有限资格与剩余实际门

qualification/hard_mac_boundaries.py声明42项有限标量/状态用例；包括零trial、24合成拒绝、首个接受、未完成拒绝、动态proof上下界与错候选字。
其异常分支要求ValueError，其他异常不会被当预期拒绝；源码/stdlib/runtime/舍入模式在前后核对，禁止NumPy/Torch导入。
这42项不读取原NPZ、不做模型、LP或真实端点，不能代替真实NPZ解析/完整Owner/资源上界或科学成功。
本审阅不新增执行要求，也不声明该资格已经运行；后续以冻结实际资格收据、S2收据、完整metadata/发布回读和唯一实际科学终态为准。
