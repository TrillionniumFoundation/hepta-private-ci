# Buffer R2 完整候选独立静态审阅

## 结论和真实范围

本次已读修订没有发现确定数学、接线或终态阻断。它使f1第二目标在同一原H下改为严格等价的u64偏移判定，并未证明实际SMT会在原预算内完成。原V1的UNKNOWN仍是未完成，不是反例或PASS。Root仍唯一发布/派发者。

完整读取R2的24件143581 B，MF3667 B / 717141cb5f0dfb687de60ebcfdfb06db14b5af65ef2b465598c8d7c006637137；另读取原9Python。共33件220435 B首末全文、SHA、版本与EOF相同。新五个变化/新增Python按13hunk、217增/4删精确重建；其余五Python逐字相同。本轮不重复执行或扩大上轮继承leaf/Core/输入范围，未重读1,080文件compiler树、Z3库或原二进制image。

0 import/AST/simplify/parser/SMT/Native/H/模型/Git。全文身份和机械比较记录在READ_IDENTITIES.json；这个报告不提供实际资格、runtime可用性或新solver结果。

## 1. 任意u64地址的 iff

令M=2^64，P/L/A均为u64，I=(A−P) mod M。原H[9]为L=0或(P≠0且unsigned(P+L)≥P)。在该前提下：
L≠0且P≤A<unsigned(P+L)，当且仅当I<L。

L=0时两式均假。L>0时，若整数P+L≥M，则unsigned(P+L)=P+L−M<P，与H矛盾；所以整数P+L<M。A≥P时I=A−P，结论直接成立；A<P时I=A−P+M≥M−P>L，两式均假。P≠0虽非引理必需，原前提仍保留。

这覆盖任意64bit A，包括实际offset+i回绕；没有加入offset+8不回绕、路径互斥或coverage假设。不能去掉原非回绕H：跨M区间一般不满足此等价。新代码直接结构核当前assumptions[9]与同一machine.loan P/L构造式，不从历史脚本或旧SAT推定当前前提。

## 2. 完整 fault 库存与模型不变

BufferMemory只新增byte_bounds列表，并在原一字节合法权限分支记录(slot,path,address,allowed,fault)。原fault仍加入原列表，随后原state.path=simplify(path∧allowed)、读/写和Array操作不变。将这两段被动登记逆去，整个memory源恰等原文件。

helper核当前goal与Or(全部原fault,False)同AST；每条记录slot有效且唯一，保存的fault等于该slot原对象，等于And(原path,Not(原allowed))，allowed等于同P/L/A的原三项谓词。记录数必须等于实际byte_loads+byte_stores且在1..8。所有未登记fault按原序/原对象保留，包括错误权限及其他访问类型；不存在删掉“不像byte”的坏路径。

仅以同一原path替换对应¬allowed为¬ULT(simplify(A−P),L)，最后构造整个Or。依上述逐项iff，在原H下新旧goal严格等价；改写不回灌machine.path，不改变终态列表、8回边cutoff、索引义务、abort前缀、完整Array或return值。

## 3. 只接入 f1 第二目标

proof明确 if name=="f1" and index==1。原query_once、differences、machine_counts、七目标元组、原20H取得及条件范围均逐字相同。f3 bounds与另外十二目标没有调用helper，其他十三目标的公式、模型及假设保持原样。

helper返回的goal原对象和原assumptions对象进入原query_once；solver.add后仍核21个实际assertions逐个eq，完整保存该查询，再唯一check，最后独立保存result。没有新假设、隐藏check、ctx-solver-simplify或解析回跑。source_identity新增bounds本地源身份，运行时首末源码/solver身份链仍成立。

receipt核body reduction、指定f1第二query与独立result的同次关联，且f3 body/query禁止出现reduction。它核完整根的字节/SHA和计量，并依靠已固定producer的运行时AST.eq；没有把纯JSON哈希当成独立逻辑证明或执行授权。

## 4. 有界新工作和失败

N条byte记录的成功.eq精确2+3N，simplify精确2N+1，sexpr精确24+7N；N=8对应26/17/80。上限32/17/80；每根已返回文本≤65536 B，合计≤131072 B。record保存started/returned、字节、elapsed、首错；这些是返回文本帽，不是Z3底层printer峰值保证。

所有纯工作扣原60秒main门；每个操作前/关键操作后检查原deadline，构造也在有限N/fault槽4096内。receipt再次核≤80根及128KiB哈希输入，仍受原outer deadline。若helper、序列化、cap或solver失败，complete不能提升；失败query可作为最后unstarted项保存，实际终态仍须非零/未完成。

原14 main +4 negative共18checks、原10cases保持；完整预期6SAT/12UNSAT/0UNKNOWN，不能在本审中称已发生。未执行的剩余case保持not_run。f3仍用旧bounds，其他目标可能继续超时，本修订不承诺实际通过。

## 5. 最终入口和资格闭包

entry只增ORDER中的bounds以及source_revision=2。逐字复用原binding/reference/decode/machine/qualification_cases；四个指定SAT错误模型、image变更拒绝、缺前提拒绝、whole-affine越权拒绝没有改断言意图。

SOURCE_FREEZE为3074 B / 084fe7e656defabb4decd230d563006a49be8c2b69b89994f091e05732686c40，20 payload共133523 B，十Python，单件≤65536 B及≤32文件门有余量。冻结文件全部与最终MF相等。request使用准确新root、上述freeze、原457 B selection SHA4c62041db0331dc95e9f100be8aaf7327b5ef8159ca6aa9fb3ca7886dc1c7c63和新v2 key。

七继承来源及原六输入、d3e2c901 compiler、4e0225bf runtime来源在新bindings中保留；它们的实际读取与首末验证仍由原entry执行。本轮按前轮限定独审与相同pins衔接，没有宣称重新实读compiler/solver/image全闭包。

main60秒、negative20秒、outer160秒、H180秒、512MiB/CPU100，query1MiB/main18MiB/negative8MiB、单metadata2MiB、总32MiB/64files、成功准确39件均不变。原Book256MiB与未逐次计量的继承identity有限上界分列，新增纯工作没有冒称为0费用。

源码发布A–E物理行数为344/408/408/410/113，五个相同Python可按原正常ref映射复用；本审不作Git存在性或发布成功声明。

## 6. 收尾及限制

原first_error/cleanup、proof保存、source/input/selection首末身份、RESULT/MF、两次完整库存、39件相等门与stdout flush后deadline逐字复用。保存RESULT不是独立H0；Root须核实际完整持久终态、双EOF、全部查询/result与39件原件。

原Buffer V1失败在新PRIOR_FAILURE中准确列为H1、SAT后UNKNOWN(timeout)，不重分类。本轮读的是该固定来源描述，没有冒称又独立拉取四份历史执行原件。R2只证明源码条件性等价和闭包未见阻断；f0调用器、三buffer借用与发布、真实硬件ISA、公开lowering_refinement和whole affine仍未闭合。
