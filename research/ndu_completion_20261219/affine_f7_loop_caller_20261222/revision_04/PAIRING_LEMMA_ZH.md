# R4 Batch A：原 ABI 假设下的完整终态配对
这是 SOURCE ONLY 两 helper；没有 parser、simplify、SMT、H、Native 或模型执行。原 R3 全部保持。
本片尚无资格入口或实际通过，不可单独派发。后续 proof/receipt/entry 将复用原7+4查询，不增加 owner。
## 原件与新增事实
原始模型是 R3 的两个完整执行器；源级默认 merge、State.fork、apply_call 和 LeafExecutor.memory 均有具体原 SHA 绑定。
State.fork 复制 registers/flags/stack/stack_words 四个 dict；Array/visited 是不可变表达式/集合。不会令两个 pending 状态共享可变寄存器字典。
普通 Core/机器分支按 P∧c 和 P∧¬c 分流；abort 同样分割；jump 单后继；终态与 cutoff 退出；删除常假路径保持域。有限归纳给全部终态对互斥。
apply_call 还有 P←P∧layout 的过滤。它可能删除路径，但不能产生重叠；被过滤的坏布局仍在原 ABI fault 义务中。
实际 layout 包含 before_sp&15==0；before_sp=initial_rsp−1960。因此原 initial_rsp&15==8 蕴含该布局项，不能把它冒充无条件 True。
pairing_design_v1 中无条件 guard 双射是正确的保守门，但可能拒绝这类额外 ABI literal；本片明确按原 H 做条件化规范化，不原地修改旧设计。
## H 只能是原十五断言
原 R3 第六实际 query 的15个 assumption与原 violation各自 SHA 固定在 pairing.py；identity.py 按 R3 同一 DAG descriptor 算法重建身份。
这里没有新假设、没有替换原 queried u64。helper 与实际 query 必须消费同一原 machine.assumptions() 列表；任何指纹不等都失败。
默认纯 simplify 每个 assumption，将其正 And 平铺，得到至多32个已由 H 蕴含的 signed literal。
guard也只用默认 simplify和And交换结合幂等；若 literal AST与已假定literal的原子 .eq且同极性，可删除为 True；反极性则整条路径在H下为 False。
只在原同 context 内使用唯一 AST id 建索引，真正消去和双射仍 .eq；不以普通哈希碰撞充当等价。
每次消去保存 fact ordinal/同反极性；fact保存其原 assumption序号及规范literal身份。不存在ctx-solver-simplify或额外Solver.check。
若默认规范化不能识别原路径与原assumption之间的逻辑关系，方法必须报unsupported；不能补造相等或暗中调用solver。
## 完整行和内存
原每表最多512行；每行kind/path/value/memory完整计入首遍身份。非假abort一律不支持；只有明确 False 或与H literal矛盾的行可以带证书删去。
所有剩余路径唯一、完整双射；新guard仅在H下等价于原guard，所以其互斥性也是在H下继承的。
每个结果字64位，要求整个 observable Array严格等于同初始 M 的 Store8(M,returned_word)；地址0..7是既有模型的结果投影，不是物理地址0。
这一结构门核 return字与memory读回一致及没有额外写入；正常结果有相同字时，八字节内存函数性相同。没有假设其他可观察内存可被忽略。
## 等价式
原 D_old=(abort差)∨(¬abort_R∧value差)∨(memory差)；新的 D_pair=∨_i(P_i∧(r_i≠m_i))。
固定赋值满足H时：没有规范路径为真，双方原默认0/M和abort假，两个D均假；否则互斥给唯一相同路径，双方选择对应返回字和Store8。
对应字相等则两个内存相等；字不同则原value项已真。故严格 H∧D_old iff H∧D_pair；不声称H之外双式相等。
该论证不依赖coverage；原coverage、cutoff、invariant和abort义务全部保持。对任意外部列表无此authority，unique guards不能代替互斥源码引理。
## 具体接口与计量
paired_observable_goal(theory,machine,reference,observed,assumptions,old_violation,source_identity,state) 返回一个Bool AST；state记录等价证书和partial费用。
exact types、machine.outcomes对象和六个原源SHA要匹配；固定proof必须直接传本次唯一两模型的原返回值，不能接受外部行列表。
原目标与15assumptions先核同实际R3指纹，再规范化；每行原身份/新身份、逐pair映射、literal消去、两遍DAG身份都保存。
identity_only只是R3 inventory/fingerprint前缀的字节派生：根改为最多4096个同context Bool/BV/Array，删除emit/parser；其descriptor语义不改。
最多两遍65536node/262144edge/32MiB descriptor；pure simplify全局4096；Store/Extract各8192；guard pending131072、visits262144、literal总131072。
512×2行、32facts每行加两pair/一memory比较给 structural_eq最多34816；新constant构造恰Bool2/BV64八。
原实际385×2行且无删行时，默认simplify最多4×770+15=3095；不是已经发生的计数。所有实际尝试/开始/返回/耗时必须由本次state记录。
不构造 n×m 个目标对，不做每行一次check；仍只有原第六一个query。字值AST同一可删去该差项，但最终即使False也必须真实check。
本片不保证guard双射能由此有限规范化识别，也不保证剩余query在60s内返回；失败即未完成并保留旧UNKNOWN。
## 后继最小接线
proof仅在原第六query前调用helper，前五已完成记录不丢；同一个 assumptions 对象传给helper和query_once。原第七保持。
新record明确区分original_goal_sha256与equivalent_goal_sha256；后者须等于本次serializer最后一个ordered assertion身份，且保存脚本/parsed/solver三者一致。
receipt需核全部行、pair一一覆盖、Store8/原H身份、实际费用与原七项，不把完整helper证书当SMT结果。
主60s、负40s、IO160s、H180s/512MiB/100、1MiB/query原帽保持。proof前后deadline都用原t.check_time；异常不覆盖首错。
所有旧source/result不改；F7/F8/full-affine/硬件/公共lowering/production的未闭合边界不升级。
