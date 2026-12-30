# NDU 有限规则消费者：独立执行前源码审查

## 结论与本次边界

对冻结协议 `f69debce8358dfc53f33983b777f326154a8b7a8a388d2d164d292e6d7e7db40`、五份消费者源码和数学设计逐行只读审查后，未发现阻止按该协议进行一次有界尝试的静态正确性问题。结论只是执行前源审：本审查没有导入五个模块，没有运行消费者、规范化规则、BDD、SMT 求解器、原 checker 或被审 ELF，也没有重编译 HIA、执行模型或训练。

独立标准库读回核对了协议中的 **42 个输入文件**：实际长度和 SHA 全部匹配，全部为协议要求的绝对、无符号链接普通文件。读回时 `qualification/` 尚不存在。原第五查询仍是 UNKNOWN / out of memory，原执行仍为 exit 1；本次审查没有改变这一事实，也没有先行宣称新的组合精化完成。

机器可读核对见 `INDEPENDENT_RUNTIME_SOURCE_READBACK.json`，12,811 B，SHA256 `d87c0050fd47af2d6d269a90b0cba8d5cb71a0fe7d247125c6d4ec580fe56dbf`。该文件仅记录文件身份和既有 JSON 回执之间的相等检查，明确标注新语义规范化、BDD、solver、native 调用均为零。

## 冻结源码身份

|文件|字节|SHA256|
|---|---:|---|
|`smt_ast.py`|8,370|`6cea11e12bf0d42a4ac18a7371c4c351109b44fae086c4c52699f06ed0b1604b`|
|`finite_rewrite.py`|8,269|`cf820d25763325900750d3d345cef232504a4905b5d0a62c2bd01af86baf1e69`|
|`finite_bdd.py`|8,008|`2c103b4d1e07194737d121c06bc3f0604a4a30071c57dea1127f183e953cb329`|
|`prove_recorded.py`|11,697|`769d43e51c3fda3710b881807169673dc29d6b334423da3c46c408226022c9b3`|
|`run_proof.py`|12,096|`f3959da621efb9228b1865946f05b8b4c3ebaaee239f7e38c8a85ecad21020e2`|
|`DESIGN_AND_RULES_ZH.md`|10,598|`ad5481ae140554a97cb0a30f30a28e1c8c06e41056b0d9b98befc85aa761ff98`|

## 解析与 let 作用域

`expression` 对同一层 let 的每个 RHS 都传入原来的 `env`；全部 RHS 完成后才以 `{**env, **updates}` 进入 body。这符合 SMT 同时绑定，允许遮蔽外层符号而拒绝同层重复名。两个预声明控制确实区分 `x=1; let(x=2,y=x)` 的同时与顺序解释：前者的 y 仍为 1。

`Dag.make` 对声明、常量、布尔连接、相等、ITE、无符号比较、位向量算术、concat 和 extract 执行类型及位宽检查。未支持的操作在构造层拒绝，没有 solver 或数值 fallback。全局声明集合必须恰为五个 u64 参数、RSP 和原 caller byte array；恰有四个 assert 和末尾 check-sat 文本标记。该标记不执行。

审查同时读了原第五 SMT 的开头与完整差异结尾。前三条实际 caller 前提与代码构造的 RSP 范围、栈对齐式一致；末尾包含 abort 差异、非 abort 条件下的完整返回字差异、caller array 差异三部分。消费过程不通过增加 n/b/d/m/delta 的合法范围假设来缩小原 320 位输入域。

## 等价规则和保守抽象

高低位规则只在同一 typed word、互补切分、同宽常量的完整二项条件上匹配。对 unsigned `x = 2^k H + L`，`H=0 且 L≤c` 与 `x≤c` 等价；`H≠0 或 L≥c` 与 `x≥c` 等价。`c<2^k` 由 low extract 的类型和常量范围保证。单独高位零与 `x≤2^k−1` 的替换、unsigned 端点规则均正确；未把规则用于有符号比较。

全一/差一编码要求每个叶子确为同宽 `U`、`U−1` 的 ITE。只有最低位可变，因此 bvor 对应布尔 OR，外层 `bvnot(value)=0` 恰表示编码条件成立。反向 ITE 返回条件否定。该实现不把任意掩码解释成此编码。

每个不同且同宽的项对共享一个 `(E,L)`，相等映射为 E，正向 ≤ 为 `E∨L`，反向 ≤ 为 `E∨¬L`。真实 unsigned 值总能给这两个布尔量赋值。不同项对不施加传递性或算术一致性，会增加抽象赋值，不能排除真实反例。因此整个抽象差异恒假足以推出具体差异恒假；非零抽象只能表示未证明。

乘加、concat、extract 等剩余算术项保持 typed DAG 身份。它们没有在此消费者中求值、近似截断或按未经证明的代数关系取消。抽象无需重新证明乘法的数值界；原 checked 算术是否 abort 仍是完整公式的一部分。相等与顺序遇到 ITE 时按其条件分支递归展开，这与具体 ITE 语义一致。

## ROBDD 与完整终态

BDD 的节点唯一表、相同子节点归约、固定 tuple 变量序及子节点严格递增检查形成有序约简图。AND/OR/XOR 的终态规则正确；递归取两端最小变量作 Shannon 展开，NOT 交换终态，ITE 以布尔恒等式构造。按递归结构归纳，BDD 0 表示全部抽象赋值下为假。缓存和交换参数只复用交换律，不改变语义。

`parts` 校验完整原公式的三项结构，返回值必须是完整 64 位；没有仅比较 status 低位。`raw_outcomes` 保留两侧各 17 个实际 ITE 终态，核 14 个 abort guard、全部返回叶、默认值及 caller array。内存每个分支和默认值必须逐节点等于同一原数组，且与返回 ITE 的 guard 顺序一致。未支持的非同一残余数组在抽象层拒绝。

完整原差异首先必须得到 BDD 0。随后每侧 17 条 guard 的并集还必须为 1，每侧全部 136 个二元交集为 0；两侧完整 `(guard, kind, returned constant, memory)` 多重集合必须匹配。多重集合匹配不会单独保证有优先级的 ITE 等价，但此处同时具备覆盖、互斥、原始 ITE 保留和完整差异式检查，所以没有丢失优先级语义。零 guard 可以被保留并匹配，不能据此宣称该终态可达。

## 控制项和失败状态

静态核对六项检查分别为两个 let 控制、完整原差异、非法返回 2 改 0、最终比较反转、未支持 signed order 拒绝。错误返回只改一个 machine 返回叶；反向比较同步改两个互补 guard，保留其余前缀。二者必须得到非零 BDD。这是防止消费者一律接受的控制，不是新求得的具体反例。设计中 `n=b=d=m=delta=1` 的反向比较示例给 left=0、right=1，与冻结 HIA 源的算式一致。

原差异非零、终态不完整、负控被接受、未支持语法、时间或节点上限等均不能得到外层 complete。即使内层先完成，写 derivation 或输入末查失败仍使外层 `combined_refinement_complete_under_existing_models=false`。强制终止或输出无法落盘时，外部执行器原终态仍需独立保留，不能用预期 JSON 替代实际回执。

## 旧回执复用和资源合同

独立读回确认原 RESULT 嵌入的 validation 与独立 VALIDATION 文件完全相等；五个逐查询结果与 aggregate 相等，每份 SMT 的长度/SHA 与其原回执相等。结果依次仍为 SAT、UNSAT、UNSAT、UNSAT、UNKNOWN；第五项原因仍为 out of memory，原 87 个前后输入身份相等，原 terminal exit_code=1。

`prior_evidence` 把这些回执、原协议、义务名称和实际 Core/object/ELF 绑定在一起。最终 ELF 为 `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f`；原第五查询为 27,766 B，SHA `c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a`。旧前四项是复用已经审阅的求解回执，不是本次重新证明或重新调用 solver。

runner 直接从哈希核准的消费者源码字节加载，不消费 pyc；禁止 solver、数值模型包和 producer 导入，并阻断子进程、网络连接、动态库加载等实际未需要的路径。它不是对恶意 Python/OS 的安全沙箱证明。前后 42 项身份及协议字节必须保持一致，结果目录 create-only，不能覆写旧结果。

源码实现的资源值与协议一致：512 MiB 地址空间、单 CPU、nice≥10、CPU 90/95 秒、内部共享 60 秒和外部 180 秒；DAG、BDD、缓存、输入、输出均有明确上限。此次只读审查没有预测实际耗时或空间必然充足，也没有运行其中任何门。

若未来这一唯一尝试完成，恰当结论是：**在原独立 Core/x86 模型、语义扩展、artifact 绑定、旧 solver 回执和新 Python 消费者实现的信任边界下，原四项结果与本次完整第五差异证明组成精化证据。** 它不会抹除原 UNKNOWN，不证明整个 HIA 语言、真实概率律、checkpoint 能力或 NDU 收益；没有新增 ABI 重放或模型质量评估。
