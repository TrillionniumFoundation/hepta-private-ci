# 非线性异步 cell：源码静态审阅与最小进度补丁 V1

## 1. 版本与执行状态

本件独立静态审阅完整原 async_cells.py、experiment.py、协议，随后按根代理明确授权编写一个最小可观察性补丁。补丁由本审阅者编写，须由根代理另行复核，不能把作者自查写成独立资格。

| 对象 | bytes | SHA256 |
| --- | --- | --- |
| 原 async_cells.py | 11401 | ad67ef0587bda7a2be6227d6abf682b9e894750bc6bacdc2b44fabf9d12a28e5 |
| 补后 async_cells.py | 13358 | 202afd7d84c0281740ae8611a4d0e7d43e072664c5fbc2153324120fbf3a8603 |
| 原 experiment.py | 11198 | 13fbe75b3efd933d997ff2eae80ad3f5370b947f643dd7fca1f1f21433b8b11b |
| 补后 experiment.py | 11859 | 695a479bf1518547b5bec790d4f4012e1171611e7900de7089f538fc0a00c321 |
| 已读 PROTOCOL_V1.json | 1805 | 37b42b6edaa63629665b485d54fa1e657a7c037989697bfd73c1e93c908cddf2 |
| 保持原字节 quadratic_chart.py | 8147 | 46a6128a77051888f0ba1b96f644d61439552168bc8640c0f3944480bd9b389c |

补丁前后源均保留；PARTIAL_PROGRESS_V1.diff 为8812 bytes，SHA256 997f5376b11e32e44e4e8e85ff99da823dec0491d5fead8c673789337978e6c6。仅两个新模块作 AST parse，未 import/执行。新增数值运行0、控制执行0、云任务0、NPZ读取0。外层云 bundle wrapper 不在本次已审来源内。

## 2. 对数学和固定实验的对应

instance() 的 A=I、两个 Q 与已知物理F及R一致。run_async 从零开始，derive_contract 接收 rho=1/4、epsilon=2^-(bits+1)，不调用旧 solve。

事件k以owner=k mod2更新；本坐标读状态k，另一坐标读max(0,k−tau)。query逐坐标从对应历史版本取值，真实编码再解析，随后才计算 H_i。时间戳、owner和版本规范性检查符合定理。源内构造保证值确实来自相应历史；接口本身不证明外部发送者诚实。

更新 d_i+read_i−H_i(read) 与固定点定义相同；本坐标读当前值，未更新坐标保持history[-1]。rounded值进入状态k+1，每个完整2事件窗口覆盖两坐标，盒门限在读前和提交前分别检查。plan_events 迭代E←qE+epsilon，取首个残差上界达标epoch；数学审阅已经证明首个epoch10，因此预算20/50成立，没有差一位。

bits8 强制2事件，即使planned_events为None也只完成这两事件，未达目标如实返回budget_without_target。最终两个H_i在同一个final向量上评价，后验残差不混合版本。

REF仅用于experiment外部审计，未传给run_async，也不在其模块内。制造目标的构造本来已知根；“未传入迭代器”不表示真实未知问题的盲测。独立physical_F通过物理参数图计算，正确核查组件计算路径。

## 3. 预定计数与口径

设计仍为3个完整数值调用、8个控制组、16次预期拒绝。其中packet7、schedule4、configuration5；5个run_async前置拒绝均在Work创建和事件循环前。此合计为静态预期，不能写成通过结果。

若全部按协议完成：更新事件20+50+2=72，最终审计另6行，所以run内行评价78；主轨迹query成功72，query和reply序列化144条。另有独立physical_F评价7次（3轨迹审计、3合并、1参考根）和75个历史状态审计。packet控制的8次查询入口（1有效、7预期拒绝）单列，不能并成主轨迹成功数。

update_rows_completed在舍入完成后增加，events_completed在状态append后增加；两者含义不同。Work快照计显式Work方法，不包括每一个Python底层指令；整个进程成本还包括范数/比较、来源摘要、JSON、预算计划、独立审计及结果写入。

reply只序列化计logical bytes，提交采用同进程rounded值，没有真实reply接收或物理网络传输。context实际序列化一次，向两个逻辑recipient分发的字节另按2倍计。没有并行吞吐或网络压缩胜利的证据。

## 4. 原失败记录缺口与授权修复

原run_async的Work/counts/history/trace仅成功返回时可取。普通晚期异常会丢掉细粒度计数；experiment虽然诚实写内部工作不完整，仍只有调用CPU/wall。本件报告该具体缺口，根代理授权修复。

现在public run_async要求调用方提供空plain dict（也可省略由本函数新建），从preflight预挂status/stage。内部_impl创建Work、counts、history、trace后立即挂到共享progress，记录最后尝试的事件和owner以及计划预算。

finally先移除不可序列化的_work引用，再保存Work快照。普通异常保留error_type/error/failed_stage；快照本身失败时另保留snapshot_error并传播失败。只有finally完成后才置status=completed和scientific_completed=True。返回目标未达但正常结束的粗网格运行仍是已完成调用，不会被冒称目标已达。

experiment在调用前预挂progress；失败记录区分部分进度是否可用、工作快照是否成功。原5个前置拒绝传入独立空dict，并在原控制组内核对preflight失败、没有创建Work、没有科学完成、没有_work残留。没有新增数值调用、故障轨迹或旧套件重跑。

普通Python异常后的进度可以随最终结果序列化；强杀、机器掉线或终态未知时，内存里的progress不能保证持久化。外层wrapper仍需保存已观察终态/成本并对完整未知量用null，不能由本补丁宣称崩溃恢复。

## 5. 根作者的理论修订已静态核对

原数学审阅绑定8d9d5a…版本。根随后修订THEORY_V1_ZH.md为6550 bytes，SHA256 fcc19f99ca1986cbd40d5392faefeff82fa60316e3ecf3988d51f67a6da38aca，已再次全文阅读。

新增z^0∈K、tau/B整数，固定epsilon明确limsup，局部目标d_total=Σd_i及eta_i定义，以及Lambda8=(2^-8 Z)^2。此前指出的表述前提均已闭合。合并反例的两个局部目标仍应按各自H(v_i)理解；源码merge_interaction明确返回individual_targets，未把它说成各自满足原d。

通用C1,1定理采用兼容的诱导无穷范数和包含闭盒的可微邻域，这是数学审阅明确列出的解释。固定多项式实例全空间光滑，满足该条件。有限执行的结论仅限满足覆盖的已执行前缀。

## 6. 接受意见与剩余边界

对固定二次实例，没有发现事件、算式、预算或成功路径计数的实质错误。进度补丁保持原科学计算和控制数量，仅改变观察和输出记录；AST静态解析通过，运行结果仍为0。根代理须独立复核补丁并审阅外层wrapper、source freeze和云终态处理后，才执行唯一授权实验。

此项只支持同进程两个逻辑cell的合成研究，不是物理去中心化训练，也不证明任意LLM可逆、无导数信息或端到端收益。显式全域Hessian界已被使用；0autograd不能解释为梯度信息免费或不存在。
