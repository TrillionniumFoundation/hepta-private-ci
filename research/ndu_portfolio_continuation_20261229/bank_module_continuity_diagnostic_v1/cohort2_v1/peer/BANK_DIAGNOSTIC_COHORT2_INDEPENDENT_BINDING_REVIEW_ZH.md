# Bank diagnostic cohort2：独立具体绑定审阅
状态：PASS_SOURCE_CONCRETE_BINDING；本报告不授权或执行任何普通测试、compose、H或provider动作。
审阅者：general_ndu_solver。仅不可变原文读取、UTF-8/SHA256/Git对象身份计算、JSON与标准patch重构；0 Python/AST/import/test/model/owner/science/provider/Git ref。
完整30件输入是私有具体绑定包85955a8c0684f9068e8cde77e8b342527b2ea7b9，3,798,267 B、SHA256 f2acabf7ffac17a5913a852f713815870d465fcc59639d3c4557810321d27d6d。本报告不附该包、私有路径、环境/输入详情、旧stderr或owner数据。
ROOT源码接受0440a05fc67d109f8332d8e19ec767ad5794a595；旧普通失败接受aaf638d8f6152021846979580a2bd9a71ae0e39b。当前没有发现必须修改的具体绑定问题。

## 24项独立核对

1. 全部30成员的bytes、SHA256、Git blob身份与行数均与完整包文本一致；28项map与29项freeze逐项对应。原件总量3,492,715 B与声明相同。身份核对不是声称重新审完旧425全部语义。
2. ROOT已接受的V2修复仍只将诊断文档中的五整数version元组写成list，以匹配JSON读回；原版本验证仍使用tuple，原guard与三个允许新模块名不放宽。当前具体绑定不另改科学逻辑。
3. 新普通和science模板使用完全相同的434项源索引、6,429,575 B。与ROOT接受的b380ebdd6eb69cbaf9982cbd838d8ad6719ce357比较，全部path/bytes/SHA/Git字段一致。仅该索引两条修订行额外含lines描述；不把可选描述差异误判为源码身份变化。
4. 对旧同范围具体RUN，434路径和顺序不变，432项内容身份不变；仅continuity.py与SOURCE_PROFILE_MODULE_DIAGNOSTIC_V1.json变更。两项都精确对应ROOT已接受的源修复。
5. source_clone仍是原428项只读来源；九个overlay合并后恰好434个唯一有序路径，新增六个路径。每个overlay全文均与新源索引的三项身份匹配。metadata会复制到新根，不修改旧clone，复制前后都取snapshot。
6. builder256行仅替换一个固定fresh-root字面量。标准unified hunk旧/新各行及重构字节精确；其余逻辑和原资源/写入/错误门保持。
7. 另外六份JSON差分分别20/21/49/4/5/6项。已按JSON pointer和相应原编码规则重构，不依赖作者exact_reconstruction布尔量；所有after正文逐字相等。
8. 两个RUN均按原sort_keys/紧凑ASCII/LF编码，bytes/SHA256/Git三键与metadata输入嵌入身份相同；input中完整run/ordinary_run与独立文件一致。
9. metadata H模板的内联builder全文、完整stdin与stdin SHA均指向本次确切新原件。普通H模板指向新源内原RUN_ORDINARY_TESTS.py、新普通RUN和其SHA；science模板仍指向launch_bank.py、新RUN和缺省AUTH占位。
10. 三个本次请求键相互不同且都不同于对应cohort1键；普通与science键分别等于各自RUN的request_id。所有根路径派生一致，旧科学/普通输出根没有重命名或借作新输出。实际路径是否仍fresh必须由未来正式metadata门观察，本审阅没有观察主机。
11. 原八项private输入绑定和十四项selected environment身份逐字段不变；七份stdlib运输源码全文保持。未来metadata仍新鲜核验这些真实文件，不能把既往ROG观察当永久成立。
12. 当前33项composition generation与16项bank generation均按原声明编码独立重算，并与各自RUN和每条完整434索引联结。没有只替换顶层generation标签而遗漏成员。
13. 普通入口仍为test_module_continuity.ModuleContinuityTests的原六方法。RUN中的方法名字、同一19项import roots及嵌入unittest命令均与原文一致；argv只有新根前缀重绑定。没有调用旧Bank6或生产compose。
14. 六方法共享原DEADLINE_NS=module_start+15秒。19次take的纸面账为1+4+4+4+2+4；其中17返回、2预声明预算拒绝。69个临时模块对象、三份完整诊断和一份pending编码前缀的范围与原测试一致。
15. 保守已预留units上界为17,825,792；再加两个失败take各最多65,536，attempted上界17,956,864。两类计数区分；它们是冻结计划，不是本轮已观察动态计数。原实现的非退款/首错语义由既有源码接受约束。
16. 普通资源仍为20秒完整子树、5秒清理、45秒外层，CPU时间20秒、affinity CPU0、cgroup 2GiB、进程AS16GiB。H timeout45秒及memory_max2GiB与之相符。没有把CPU0误解释为零物理费用或零CPU时限。
17. 每流512KiB、父FSIZE/ZIP/最终展开32MiB及2MiB单件源门保持。434源加九正常控制原件=443 pre-manifest，含manifest444；硬帽445 pre/446 total不扩大。
18. 九控制和manifest的保守展开上界为6,429,575+8*2,097,152+2*524,288=24,255,367 B，小于32MiB。归档源码还实际检查manifest加入后的总展开量。不能由此声称任意异常文案都保证适配成功。
19. 原launcher只在原supervisor确认complete_tree_quiescent后收全源/actual ZIP；逐成员大小/CRC/SHA和完全名单检查保留。完整carrier输出flush后再次检查45秒截止；没有使用“打印成功”替代权威退出0。
20. 原诊断cohort1为唯一一次failed/1、六方法五PASS一FAIL，完整旧交付和ROOT失败审阅仍被引用。cohort2当前0、最多1、诊断全生命周期最多2；历史Bank425普通与原compose失败分别计数，没有清零或退款。
21. scientific模板仍保留原单一Work100M/300秒及原失败compose计数1；其maximum_new=1只是待未来单独授权的上限。metadata源码拒绝预先存在AUTH，且只生成含REPLACE_AUTH_SHA256的调用模板，不生成正面EXECUTION_AUTHORIZATION.json。
22. 即使本次普通测试将来通过，也只覆盖原模块guard诊断、JSON原件、首错和pending留存。它不证明真实lazy-import根因、模型输出、效用收益或未来active-owner闭环已成立；实际compose继续未授权。
23. metadata请求仍是60秒/40 CPU秒/AS512MiB/FSIZE2MiB、H65秒、stdout512KiB；543,180 B输入与134,107/126,794 B两个RUN均在原门内。当前没有运行其中计划的七份stdlib AST检查，也没有materialization。
24. 明确安全allowlist仅允许指定builder、合同、静态账与纯源码修订及allowlist本身；私有RUN/H/input/完整packet-map-freeze、旧stderr/stdout及DB/WAL/SHM不得递归公开。本文只给脱敏审核结论；不可用本报告扩大原公开清单。

## 结论和执行边界

未确认must-fix。ROOT可据这份静态审阅完成新的metadata/单次普通测试授权决定，随后由Runtime唯一执行。仍需新鲜metadata权威退出0与完整原件验证；本审阅不代为证明当前机器环境、文件存在、空间或时限可完成。

旧失败原件、旧源版本、历史已付成本及全部原帽继续保留。当前科学模板没有compose AUTH；不得把普通通过或本报告当作生产组合许可。也不得为收取失败重跑普通或科学。

已完成核对：30成员身份、28map、29freeze、7精确before/after重构、434完整源身份投影、33/16 generation、原六方法与19take纸账、RUN/H字面联结。包内未声明的全仓语义、环境全动态库、物理费用和原实际之外的统计结论不在范围内。
