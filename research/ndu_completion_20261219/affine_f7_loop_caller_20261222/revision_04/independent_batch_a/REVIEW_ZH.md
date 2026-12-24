# F7 R4 Batch A：两 helper 的独立静态审阅

## 结论与准确范围

对本批 identity、pairing、引理与来源绑定，未发现确定数学或正常调用路径阻断。结论只覆盖已经冻结的 Batch A，不包含尚未审阅的 proof/receipt/entry 接线。
原五件共31,070 B已完整读取、末次逐字回读一致；另复用8件此前完整读过的固定执行依赖，新读2件原R3查询文本/结果元数据。
本轮0 import/AST/simplify/parser/SMT/H/Native/模型/Git，未改任何原文件。一次文件工具响应未给出files列表，随后分两次完整读回并核全部pin；不是候选执行或研究失败。
源根 /home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_04。
BATCH_A_MANIFEST.json：791 B，SHA256 9d95692827394efb63c4e98755f174d3f843d724f101a76f36253a40c6578a1f。
source/hia_affine_f7_identity.py：6406 B，d4d592d0851934b7ab53bc551ca8fbd98203570abfc734179dc174cc916d7be3。
source/hia_affine_f7_pairing.py：14790 B，37df332e6d53f5668f03c7d450e7d3128f10f77d2fa1470375dd9b8e79a7a057。
全部原件、依赖和实际读取身份列入 READ_IDENTITIES.json，没有把五件称为可独立派发闭包。

## 原目标与身份派生

已完整读1839 B的原caller_contract_nonvacuous.smt2及2875 B的第六query result元数据；两件与PAIRING_SOURCE_BINDINGS的size/SHA一致。
代码中的15个assumption指纹及ORIGINAL_VIOLATION_SHA256，与真实result的16个ordered original_assertion_sha256逐项相等。原result仍为unknown/timeout，本审不重新运行或重读703677 B原query。
对比原R3库存/descriptor主段：仅DAG_LIMITS改名为IDENTITY_LIMITS、assertions限额名改为roots，其余该段逐字相同；比较是字符串工作，不执行任何AST。
新根允许同context Bool/BV/byte-Array，最多4096；节点、边、arity、自由常量、sort/atom、depth、descriptor帽和原kind映射保留，不产生脚本/parser/solver。
raw根至多15+1+2×512×3=3088；normalized根至多1+15+32+2×512×3=3120。两者均在4096内，但不能由根数推节点/时间等其余门必通过。
每节点descriptor继续含sort、decl kind、atom/head及有序child指纹，根遍历次序不改变这个局部递归定义。原目标、原行和新目标身份分开记录。

## 原 H 下的规范化

每个原assumption默认纯simplify并仅平铺正And；这些signed literal由原H蕴含，没有新增约束或新变量。
guard同样simplify、And平铺/去重。同context的live AST id用于索引；删除前仍atom.eq核对，同极性删为True，反极性整行在H下为False。
每次消去保存fact ordinal和同反极性；fact记录来源assumption及规范literal身份。未知逻辑关系不被忽略，也不调用solver补等价。
假设中的相反literal、无法识别的结构或规范化差异均拒绝/未完成。不能改原H或扩充纯simplify之外的未登记方法来过门。
规范guard键集合必须完整相等，随后逐对path.eq；SHA或排序索引不是实际等价证书。
原执行器互斥由前份独审的逐fork分流归纳保证。收窄/删除路径保持互斥，H下语义保持的literal消去只继承H下互斥，不推出H外全域结论。
原机器layout含initial_rsp相关对齐，不能无条件视为True。本片正确把结论收窄为H∧D_old iff H∧D_pair。

## 行完整性、内存及默认值

raw身份完整覆盖每行kind/path/value/memory。只删除字面False或有H反极性依据的行，剩余非return一律unsupported。
两表至多各512行，规范guard不可重复；unique本身不证明互斥，互斥仍来自固定两执行器的源码引理。
每个返回字须同context完整64-bit；整个observable Array逐行核成同一theory.memory在固定0..7写返回字的Store8，不只核写次数。
对应值AST相同可以删恒假difference项；其余构造path∧(r!=m)。没有差项时返回False仍不是SMT回执。
满足H且没有活动规范路径时，原有效路径也不活动，双方共同0/M默认及abort假使两个D同假，不需要coverage。
有路径时，H下互斥与双射给唯一配对；相同字给相同Store8，异字已触发原value差。故新义务保留原返回字与完整可观察内存语义。
cutoff、invariant、ABI/address和abort等原独立义务仍不能省略，原UNKNOWN不能升级为已证。

## 计费与失败传播

call在调用前记录attempted并检查cap/deadline；真正进入记录started，返回记录returned，finally累计耗时，返回后再检查deadline。
两次identity分别保留attempted/returned、partial库存和耗时；outer错误写first_error并重抛。complete仅在所有结构和最后checkpoint通过后置true。
4096simplify是全局停止帽；原770行无删除时的3095上界不是实际已发生计数，也不意味着1024行一定能在此帽内完成。
Store/Extract各8192、guard_And1024、value/pair项512、finalOr1、structural_eq34816覆盖已声明的新高层调用；内部Z3/Python工作仍消耗原实际时间/内存。
source_identity只是消费既有准入结果，不是独立读取源文件的能力。外层必须实际验证完整source bytes，不能靠未经核实的字典。
本批没有承诺新query必在60s内完成，没有增加Solver.check或parser，也没有隐瞒未决/预算错误。

## 后继接线的必要条件

exact types、machine.t及observed is machine.outcomes不授予任意外部reference列表合法性；固定proof必须直接传唯一reference()和machine.run()的原结果。
调用前不得筛行、改kind、换内存或重建列表迎合guard门；同一assumptions对象必须传helper和真正query_once。
receipt应核原/规范行、删除证据、完整pair双射、Store8、H/原目标/新目标身份和实际费用；helper complete不能替代SMT。
七主义务、四负例、脚本/parsed/solver三方AST检查、最终H及资源门仍待完整接线审阅和Root实际执行。
本报告不闭合F7执行、F8准入、whole-affine、硬件或lowering_refinement。
