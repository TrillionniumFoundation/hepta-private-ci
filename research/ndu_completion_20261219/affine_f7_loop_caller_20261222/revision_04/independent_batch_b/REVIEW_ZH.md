# F7 R4 Batch B：proof / receipt 接线独审

## 结论与范围

本批四件31,489 B已完整读取并末次逐字回读一致；对新增接线及保存证书核验未发现确定阻断。
复用已独审Batch A及固定R3依赖；本报告不重复给A两helper完整背书，也不包含尚未交付的最终R4入口、freeze和实际运行。
本轮0 import/AST/simplify/parser/SMT/H/Git，无旧模型/原查询重放，无原件修改。
准确源根 /home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_04。
BATCH_B_MANIFEST.json 645 B，SHA256 f1dfe3954e4c6af197c722a8229000ca5b4369d91027599652f3b09480dd9374。
proof.py 16135 B，97f8c01f417c4fe14aca5b688e7c37acb97855799e6192c176be4c39349ef800。
receipt.py 13686 B，23880f2031e50988db8b5119d7ca73429653757000fd8a5a0772aae721fe000b。
详细全路径与读取身份在READ_IDENTITIES.json；文件简称只用于本报告。

## 原公式和唯一构建保持

字符串比较确认query_once函数体与R3逐字相同；原models段，包括唯一reference()/machine.run()、两次merge及六个原violation表达式，也逐字相同。
reference和observed直接传给paired_observable_goal，之间没有筛行、替换kind或重建模型。observed仍为固定machine.outcomes，helper可核同一对象。
七项OBLIGATIONS保持：原f6 Core jam引理在索引0，return/abort/bytes在索引5，第七invariant/cutoff/abort未改。
只在i==5、前五实际查询之后调用helper。该轮machine.assumptions()的同一个列表变量依次传helper和query_once，没有增加假设、缩小queried domain或再生成列表替代它。
原第六violation先由原merge构造，交helper前仍是旧式；转换记录将original_goal与equivalent_goal分开，后者才传serialize_exact。
即使等价目标为False，query_once仍执行完整保存、parse、逐根.eq、solver.assertions.eq及真实Solver.check，不以helper成功代替UNSAT。

## 源身份与时间

NEW_NAMES与source_identity纳入identity/pairing两模块，原六个partition源SHA由helper检查；其他既有模块仍走原完整来源读取。
proof开始后的一切绑定、旧callee原件消费、模型构建、helper及solver共享原deadline。helper用同一t.check_time，不获得额外60s。
source/solver首末核仍在最终status成功之前。实际caps、所有旧失败和未证明public/hardware/whole-affine边界未放宽。
新proof报告加入terminal_pairing及其真实partial状态；原整个七义务结果仍是complete的必要条件。

## receipt与实际字段闭包

check_pairing只在完整七query且各自actual expected结果全部满足后调用；配对complete本身没有执行授权。
raw根重建顺序为十五假设、原violation、reference原行、machine原行的path/value/memory，与helper首遍相同。
normalized根为新目标、十五规范assumption、全部facts、reference后machine的正常行三字段；与helper第二遍顺序一致。
已核固定reference的terminal_outcomes在每个实际outcomes.append时递增，和receipt用它检查reference全行数一致；machine使用原len(outcomes)账。
原行ordinal、原字段身份、False/assumption_false分类和删除计数保持。H反极性删除需最后一条reduction为False，正常行所有reduction须同极性。
正常行须return且whole Store8结构门真；pair索引不得重复或缺项，两边正常行集合恰好被覆盖。guard身份相同及AST-equal布尔证据保留。
同值pair须value身份相同；差项数等于完整pair数减同值数。没有按容易的路径或仅某些返回值裁剪。
两次identity的完整ordered root SHA与重建表相等，并核profile、原limits、returned/complete、零parser/solver。
第六row.goal_transform必须恰好对应原H、原目标和记录的新目标；实际serialization的根清单须为原十五假设加equivalent_goal。
保存query全字节/SHA与独立result JSON仍逐项消费，parsed和solver assertion证据仍为原完整roundtrip合同；不能仅凭新pairing布尔字段接受。

## 工作量对应

receipt中的simplify精确式为15+raw行数+3×normal行数，对应假设各一次、每行guard一次，以及正常行value/expected/actual各一次。
Store与Extract分别8×normal；structural_eq为normal的memory比较、每pair两次path/value比较及全部assumption reductions，和helper调用位置相符。
value_difference与pair_And等于difference_terms，final_Or恰一次；BoolVal两次、BV64索引八次单列。
全部已登记operation要求attempted=started=returned且不超原cap；guard_And依实际非空键构造，仍有独立上限。节点/边/descriptor和guard遍历额度保留。
这些是受信固定Python产生的实际账，receipt没有重新做simplify、AST证明或solver；它不能作为任意伪造外部记录的独立数学解释器。

## 失败和最终接线范围

结构或时间失败时第六row已经追加，pairing.partial保留；validate捕获后以SafeCoreRejected(validation=report())抛出，原status仍unknown，不增加虚假started/returned/check。
复核原run_f7：先捕获该validation留原proof，随后重抛主错误；成功且七项完整才调用receipt。未运行的第六query不要求伪造脚本/result。
因此receipt不是任意缺字段partial报告的通用恢复器；错误报告走原外层保存路径，原代码没有把此类失败转成完整结果。
最后还需实际R4入口顺序加载两个helper、完整freeze/source门、输出大小与终态门。它们尚未在本批出现，不以旧R3入口阅读代替新入口准入。
旧R3第六UNKNOWN保持；本次没有F7/F8/whole-affine/硬件/production完成结论。
