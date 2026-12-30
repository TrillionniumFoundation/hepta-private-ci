# 未来 gate 输入的精确规范化结构

此schema是新算术边界，不是原DS typed JSON schema。物理提取器还未实现。必须另行审阅每个规范化字段与完整原记录的逐字/类型/因果映射，不能凭字段相同或当前MF就宣布source admission。

所有数学量为reduced rational对象 `{"n":"有符号十进制整数","d":"正十进制整数"}`；canonical零为`0/1`，禁止前导零、负零、bool数值及JSON浮点。interval为`{"lo": rational,"hi": rational}`。sqrt witness也是该interval，只保存非负平方根两端；gate只核平方不等式、72bit网格和相邻端点，不求根。原`point.sigma.lower/upper`可明确转换成这个对象，转换源本身须保留。

顶层严格五键：`schema/source_manifest_sha256/prerequisites/rows/initial`。八个prerequisite各为`path/bytes/sha256`；path是`--evidence-root`内的明确相对路径，原件各≤16MiB。gate核完整字节和稳定stat，但不会把hash或原件名当成科学准入证明。模板中的null和空rows必然拒绝。

每row严格`index/fees/nodes`，index为0或1且顺序固定。fees严格`root/emit/refine/flow`，均exact Fraction；flow=refine+4P。最多211节点，root cash=1/16−rootfee。

每node严格字段：

```text
key, identity, history,
remaining_flows, remaining_resets, cash, entry_paid,
hard, children, p, tables, critic_Q, visible_feature_hex
```

history是原可见已发生历史的JSON列表：flow项为`["flow", share, atom_index, [四个±1]]`，reset项为`["reset"]`。root为空。children只包含合法continuation动作名：flow:U/TA/IV各对应完整16child keys；reset对应单child列表；Stop没有children项。节点单一incoming、无orphan，资源按原固定现金规则严格下降。p只在存在flow时为完整16个正概率；无flow为null。hard是实际同节点的joint hard Fraction，不允许作为actor输入。

tables严格为baseline/proposal/optimal。每个baseline/proposal记录是`choice/value/risk`；optimal是`value/risk`。risk严格包含该节点每个合法flow动作，值为`{"lower": sqrt_interval,"upper": sqrt_interval}`，分别对应该表自己的child lower/upper向量。gate对全部三表独立重做平方关系和区间递推；optimal取全部合法actions的端点最大。候选own不能沿用baseline或optimal孩子。

非trivial节点的critic_Q包含全部合法动作名，值为实际predictor输出的exact rational（如实际F64则由原word精确提升，不重写）。visible_feature_hex为完整实际输入字节，不只是摘要，≤1MiB；对应编码/字段允许集由单独feature contract资格。相同完整feature+mask必须得到同样predictor Q和actor action。Stop-only节点的critic_Q与feature为null，其policy必须Stop，不写虚假无限margin。

initial严格baseline/proposal/optimal；每项`risk/value`，risk为两端sqrt witness，value是固定mu初始区间。gate从每张表root减自己的rootfee，按h=1/2,beta=1/4和mu半半核对。

输出的`CONDITIONAL_ARITHMETIC_RELATIONS_PASSED`只表示这些条件输入之间的数学关系通过。`physical_source_admission_established_here`和`target_free_model_execution_qualified_here`始终false。完整来源与真实actor前向应由root另外确认，不能改这两个字段来伪装新增能力。
