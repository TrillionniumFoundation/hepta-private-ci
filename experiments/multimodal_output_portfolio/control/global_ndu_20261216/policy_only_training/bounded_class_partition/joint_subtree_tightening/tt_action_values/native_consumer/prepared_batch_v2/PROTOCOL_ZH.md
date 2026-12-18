# TT2304：固定程序批准入与逐次原 VM 执行

状态：冻结源候选，未运行或触发CI。旧失败保留；不承诺预算内完成。

## 原问题与固定源码

原Actions50206482207的runner原件4623ceacb5b11fbc55091f4f60b28b280470df70为passed=false，
child exit−24、timeout=false、group_absent=true；child CPU20.12149秒，总CPU20.243963秒，
wall21.505657秒。这是原CPU20/21门失败，不能更名、拼接旧prefix或扩预算补成成功。

原consumer cc6f2f97039d19c817a29cb48ce66512bec02f3f每request调用execute_program。
冻结Hepta dc7c2d68440cc030426054e19665b6f20a85290a的runtime
fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4每次调用完整verify_program；
program6656756e67180e75079c9fa3fbb2590010397d25对VerifiedProgram仍解码、规范化、检查CFG。
该类不是不可伪造准入凭据，不能用isinstance代替验证。
重复静态工作有源码证据，尚无profile时间归因；不能推算新方法必过20秒。

## 唯一变化

prepared_scalar_batch.py（8fc44f4a2376ffce497b4a1b90c43a18ce4c32fe）工厂只接exact bytes，
调用原完整verify，拒绝structured输入或规范化后改变的bytes，保留同一primitive canonical程序。
它返回不含program参数的执行闭包和仅有hash/长度/事实字段的显示元数据。
checked来自工厂自身验证，未接受调用者手工构造对象当权限，也未暴露checked或IR引用。
这是固定可信worker内部接口，不是防止敌意Python反射或module/closure改写的隔离边界。
原公开verify_program、execute_program、_Machine、56份upstream与两份HIA/Core均不改，
无monkeypatch、结果cache、跳过VM或放宽helper选择。

## 等价证明

设C为variant唯一固定、已准入primitive canonical bytes。固定checker及host/module/helper/decoder选择下，
原验证V(C)每次给出相同canonical/input bytes。新工厂实际计算V(C)，而非只相信类型或hash。
旧入口verify之后的主体，与新闭包从参数检查到return report的主体逐字相同，
仅缩进改变，以及独立模块中 .hia_static_budget 改为 hepta.hia_static_budget。
签名仅删除已在工厂固定的program，其余参数、默认值、检查均保留。

每call依旧创建原_Machine并由其as_dict获得全新IR副本；
steps、owners、loans、chains、heap、动态env和block绑定均重新初始化。
invoke/operation/report及全部整数计算、标量类型/arity、tuple参数快照、capability边界、
有限steps/heap/call-depth、trap/budget/recursion转换、资源泄漏拒绝均为原代码。
同一C及同一实际参数因此逐条执行同样指令，返回同一word、values、175ticks、
resources、program/input hashes及可重建VM记录。
保留原as_dict/散列工作，避免扩大改动。
这不声称外部CPU终止时刻、内存分配性能或全语言机器码refinement相同。

闭包持有的完整验证结果不通过返回值暴露；可变显示admission字典不含执行authority，
其内容即使被改也不能更换已封闭程序，consumer和parent另逐字段核验。
factory_full_verifier_admissions=1只数工厂；
bounded_resource_limits非None的原qualify路径可额外验证，固定TT实际仍为None。
每variant创建一个闭包，2304请求仍全部分别执行native和fresh VM。

## 固定科学与资源合同

原1152states、Rhi20086/Rlo20085顺序、分母1000、六参数、host expected tuple、
175ticks/heap0/call_depth1、N22/D17/mask5完整u64和decimal编码均不变。
每个新attempt必须完成整个2304集合；不重跑旧830、不抽case、不拼接旧prefix。
Q、LP、CDF、actor、RNG、模型/训练调用均0，accepted=false。

inner whole60秒、CPU20/21、总观察CPU≤20、AS256MiB、oneCPU、nice15、CORE0、
FSIZE8MiB、总制品8MiB、JSONL2MiB、cleanup2秒原样保留；
原父死亡guard、phase监督、快照/前后身份、失败制品、最后deadline/CPU门不变。
outer native90秒及原preflight/format/inventory门保持。

## 独立接线与验收

新目录native_consumer/prepared_batch_v2，旧源/失败原件保持。
34旧logical输入仅consumer和本protocol换针，新增helper成为35份；
20份科学输入和全部upstream/HIA/Core身份不变。SOURCE_CLOSURE列新三身份。
all inputs+runner仍须≤原2MiB。
helper由同一已核bytes compile，批准入和每次VM另有明确prepared schema，
parent保留原完整2304/JSONL/lossless SHA门，再核两个工厂准入与helper源。

先发布源/证明/审查，再由root单独一次发布新workflow/RUN trigger，绑定该新head；
本包不安装workflow、不写旧trigger、不执行H或重新触发原CI。
实际成功须完整2304条native==VM、逐条175ticks和lossless SHA、源前后一致、
全部原资源门及原件归档。任一失败都留作失败，不自动再跑或放宽门槛。
本准备仅文本/JSON/SHA核查，未AST/import/编译/VM/native/benchmark/just fmt。
真正CI须执行原just fmt；旧fmt结果不覆盖此后新增代码。
