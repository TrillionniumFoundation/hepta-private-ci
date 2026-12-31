# 共享惰性漂移账本：独立静态审查

原对象：1538dc7e0b6803ad4bd08aa0a734757418e1e0cb。修复对象：d8af6cd6a54a2d3adba4502d6d04472da8135aae。目录为 research/decentralized_cell_continual_20261229_b949/theory/shared_lazy_drift_20261231。

本次完整只读 Rust 模块、Python 参考、两份测试和 PROOF_AND_SCOPE_ZH.md，并读 CONTROL_INTENT/SOURCE_FREEZE。随后对两个 Python 文件做完整原文 diff。没有导入/执行参考模块或控制，没有 Rust、模型或科学运行，没有修改受审源码。

## 发现及修复确认

1538 的 lazy_drift_reference.py::_clock 严格拒绝 bool/float Bucket 字段，但 view 第102行只检查 row.bucket==clock.bucket，advance 第127行同样仅比较 edit.bucket。dataclass 的同类相等比较使用值相等，因此 3.0==3、True==1 会绕过嵌套桶类型合同。

最小静态序列：

~~~python
from dataclasses import replace
b = Bucket(71, 4, 19, 2, 3)
c = new_clock(b)
r = new_row(c, 7)
bad = replace(b, radius_bits=3.0)
view(c, replace(r, bucket=bad))
advance(c, Edit(bad, 0, 0, 0, None))
~~~

原 view 会接受且返回仍带浮点 radius_bits 的 Row；edit 也会接受。对全部字段为1的合法桶，单个字段换True有同类行为。这是确定的静态语义结论，不冒称实际运行复现或真实权限突破；Rust u8/u64 无此输入，数学有效整数域不受影响。

provider 确认后发布 d8af。完整 diff 显示仅提取严格 _bucket 并在 clock/row/edit 各自校验，再保留原完整桶相等检查；此缺口在源码层关闭。test_06 增加两类型×五字段×row/edit两个入口=20个拒绝检查，顶层仍12，原枚举对象不变。非Clock对象的错误名称由 InvalidBucket 改为 InvalidClock，仍拒绝；不是放宽入口。

后继 Python blob：参考8c36d81f20838e975402935221966ac7ee08b855，测试7cbd60d52aea2859aa9020521062d700bee3574f。尚未执行任何后继控制。

## 数学、顺序与整数边界

固定N、Q及0≤u≤NQ，F_a(u)=min(NQ,u+Na)在a≥0时满足F_b(F_a(u))=F_(a+b)(u)：若第一次已饱和，之后非负增量仍饱和；否则可去掉内层min。N=0也成立。

delta C≥Q时，min(NQ,u+N delta C)和min(NQ,u+N min(Q,delta C))同为饱和（N=0则同为0）。先截delta再乘N是精确等价化简，不是丢弃误差的近似。

合法顺序是旧N先materialize编辑前全部历史漂移；新增样本仅增N、旧u不变；当前编辑再按N+1收费。Rust prepared_row及Python materialized/replace遵守此顺序。旧N=0、新样本后全幅编辑的反例正确：应收费Q，若仍按旧N收费会错误得到0。先增N再补历史则向新样本收了它生成以前的编辑，不再等于eager定义。

u=NQ饱和后，零漂移新样本使半径N/(N+1)，所以不能永久压成“饱和”bool。保存u,N及10→11→12→13的稀释例正确。N=0新行采用当前clock，不继承加入前漂移，也不构成知道真实结果律的证书。

N≤10^9、Q≤2^20使NQ<2^50，u+N min(Q,delta)<2^51。Rust保留checked_mul/checked_add。累计C/tick用quotient+非零余数计算ceil，避免C+Q−1或tick×Q溢出：Q=1余数0，Q>1商严格小于MAX。

view检查前缀、无回退及ceil(delta C/Q)≤delta tick；同tick强制同累计量。新tick/C任一checked_add失败不返回部分新状态。所有输入不可变，但这不是持久事务或CAS。

## 有限控制与外部前提

两行Bernoulli参数整数取{0,1,2}、Q=2，有9个初始律对；每步3采样选项×9后继律对=27。深度2对应9(27+27²)=6804非空前缀和9×27²=6561完整路径。预期计数正确。

测试在采样时登记编辑前生成律，再按新N更新独立eager值；直接检查所有历史生成律到当前律的TV和、历史平均律的TV。Bernoulli的TV×Q正是参数整数差绝对值。确定枚举不是来自模型或自然分布的随机样本。Rust12/Python12的顺序、长间隔截断、未访问行、稀释、新行、binding/rollback、overflow及错误顺序反例相符；此处是读源码，不能计编译或控制通过。

O(1)只限固定宽度下一个有效共享上界桶的更新或单行物化；J行完整报告仍O(J)，B个独立桶仍O(B)。每次共享a/Q必须由外部依据支持对桶内所有行同时成立，完整历史必须真写入同一时钟。这些必要前提不能由ID、公开值相等或合法clock envelope推导。

相同字段的分叉、漏记编辑、结果域语义、授权、统计集中事件、来源撤回、持久恢复和真实效用均不由本模块验证。它不提供任意模型的免费TV oracle、PoUW奖励证明或foundation model能力。Rust仍未接crate；本审查未新增资格队列。

除已修的嵌套Bucket类型合同外，未在当前有效整数域证明/实现中发现第二个确定缺陷。独立执行资格仍由root另行核固定源和资源后决定。
