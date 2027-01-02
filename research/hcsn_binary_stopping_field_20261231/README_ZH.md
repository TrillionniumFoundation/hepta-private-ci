# 二元序贯停止参数场

本组件根据明确的二元观察律和每次观察成本，直接构造有理动作权重，无梯度、无样本拟合、无GPU。它是HCSN干细胞的可解释任务控制部件，不是通用语义基础模型。

## 半先验接口：参数到权重

准入已知固定准确率p∈(1/2,1)、正观察费用c，静态二元隐藏态、条件IID观察、半先验、正确奖励1/错误0、无折扣。正观察表示支持状态0。模型选择最优首达阈值m，保存从−m到m的格点及两个确定态，每个状态包含三个动作的精确Q权重、belief、后继、期望观察数与成功率。

```python
from fractions import Fraction
from tools.hcsn.binary_stopping_field_20261231.field import StoppingField, LoadedHead

payload = StoppingField(Fraction(3, 4), Fraction(1, 64)).dumps()
head = LoadedHead(payload)
decision = head.forward(head.initial_state)
# decision["value"] == Fraction(393, 448)
# decision["action_label"] == "observe"
```

forward读取已保存的权重行。加载器先对完整规范payload重新构造并核对，再建立不可变权重与状态映射。输入不是任意encoder向量；观察来源、实际费用、owner和可信历史由外层提供。

## 数学范围

令r=(1−p)/p、d=2p−1：

- S_m=1/(1+r^m)；
- T_m=m(1−r^m)/(d(1+r^m))；
- C_m=d(1−r)/(r^(−m)+(2m+1)(1−r)−r^(m+1))。

选择最小满足c≥C_m的m，价格相等时规范停止。内部V(k)=S_m−c(T_m−T_|k|)，外部立即停止。完整证明见[THEORY_ZH.md](THEORY_ZH.md)：它覆盖整个整数后验格与所有适应的有限期望停止规则，单列m=0、平局和c=0非取得边界。

实现预算为输入有理数64位、阈值至64、输出有理数12288位、artifact至4MiB、JSON嵌套至32层。工程预算不足即拒绝，不能夹紧后继续宣称无限域最优。浮点数、布尔数伪装整数、重复键和非规范分数不准入。

## 已实际执行的范围

34个冻结条件覆盖四种准确率、多阈值、七个价格等号、旧九态、m=37及m=64。原构造源产生34份实际权重，共1488个有理Q标量；116个独立吸收方程系统、496次权重forward返回、730次合成symbol转移完成。符号转移不是自然观察或设备任务。

执行历史保留两次失败：

1. 原记录器对dataclasses.replace的异常类型预期错误。Python3.14真实返回TypeError；34条件已完成，18个ValueError拒绝已留存，第19项单列。
2. 仅续执行剩余23项时，21项已拒绝，第22项万层JSON被原解析器接受。原来依赖RecursionError，不是明确限深。
3. 最终源码加入32层预检；完整数学类和LoadedHead类保持原字节。实际重新加载34份原HEAD，6个原始JSON正例、4个深度拒绝及原最后1个位宽拒绝通过，stderr为空。34次loader中的构造/document/dumps单独计账；没有重跑原forward、吸收求解或symbol轨迹。

最终源SHA256：89ebdc5e9af764c730b67ee919a4b272c5d7d1825011a24f984cc3fe6f156ad8。三阶段合并记录已独立全量只读核对：206份原始运行文件，另保留全部五次冻结；最终审查10965项检查，0新模型、参考或原生执行。前两轮仍为failed，不能写成一次完整通过。

三个阶段合计六入口为构造127、document108、serialization108、loader80、forward500、observe734。实际成功HEAD加载69次、成功forward496次、成功observe730次；拒绝入口与返回必须分开。原42种拒绝条件最终分别为41个ValueError和1个单列TypeError；连同额外深度33测试，46次negative调用中45次拒绝、1次旧万层JSON接受，后者历史不能抹除。

完整可公开证据见[evidence/three-run-field.tar.xz](evidence/three-run-field.tar.xz)，264成员，SHA256为465d2d3fd52bb5be47d6b43da71c79edb4d2070060f5c919fbdadb2678490b40。其中包含34份真实HEAD、完整参考解、原始调用日志、实际parser输入/返回、五次冻结源与协议、两轮只读审查。仅两份stderr的私有源码根路径做了明确替换，错误内容和行号保留；原始和发布字节对应表在[PUBLIC_PROJECTION.json](PUBLIC_PROJECTION.json)。退出记录中的stderr哈希仍指原始字节。

独立审查结果见[independent/REVIEW_RESULT.json](independent/REVIEW_RESULT.json)，原始206文件清单见[independent/ORIGINAL_MANIFEST.json](independent/ORIGINAL_MANIFEST.json)，汇总口径见[QUALIFICATION.json](QUALIFICATION.json)。冻结文件中的Library状态为当时记录，不表示本次交付状态；所有完整私有原件另行保存。

## 接入边界

旧九态HEAD、HIA停止核和普通Rust consumer均有自己的schema/执行资格，本组件不继承它们。它不自动覆盖任意先验、未知/时变准确率、相关传感器、折扣或多模态语义。改变p改变后验语义，改变c改变目标，均要求新完整身份与外层状态迁移合同。

一般有理先验现在由下述独立CPU接口支持；原半先验类与旧原生profile的准入域保持各自合同。解析控制、记忆与生命周期的组合需各自实际验证。

## 任意有理先验：已实现的独立接口

```python
from fractions import Fraction
from tools.hcsn.binary_stopping_field_20261231.arbitrary_prior import (
    ArbitraryPriorStoppingField, LoadedArbitraryPriorHead,
)

payload = ArbitraryPriorStoppingField(
    Fraction(1, 3), Fraction(3, 4), Fraction(1, 64)
).dumps()
head = LoadedArbitraryPriorHead(payload)
decision = head.forward(head.initial_state)
# decision["value"] == Fraction(37, 42)
```

该接口在同一静态二元、条件IID、正确奖励1、正费用的模型中接受任意64位有理先验，包括0/1及可立即停止的外部初始状态。有限继续轨道用有理比较建立；从全停止扩张继续集合，最多N+1次策略求值。生成完整Q、children、V、T及成功率，不将上界冒充终端行的精确观察Q。位数、状态、定位、运算和文件预算不足即拒绝。

首轮140保存模型、60个独立穷举条件/398策略及边界检查，共6,581项通过。另在固定p=3/4、c=1/64的7先验下，以相同目标比较三步和无界停止，1,408策略独立穷举、57项通过。新schema的CPU资格、原HIA资格和真实外部收益分别记录；生产采用仍未成立。

见[实现、单调证明、实际结果和HIA接口](ARBITRARY_PRIOR_IMPLEMENTATION_ZH.md)、[机器资格摘要](arbitrary_prior_qualification/QUALIFICATION.json)、[完整原执行归档](arbitrary_prior_qualification/ARBITRARY_PRIOR_RAW.zip)。原理论的泛用指数计数界已补强为本停止问题的N+1界，未更改输入法则或原半先验结果。

## 当前 posterior 的精确条件重基

```python
from tools.hcsn.binary_stopping_field_20261231.arbitrary_rebase import (
    propose_exact_rebase, verify_exact_rebase,
)

current = head.observe(head.initial_state, "positive")
proposal = propose_exact_rebase(payload, current)
assert verify_exact_rebase(payload, current, proposal.new_head, proposal.statement)
rebased = LoadedArbitraryPriorHead(proposal.new_head)
# 新轨道从原 current 的精确 posterior 出发；保存数组下标不一定为 0。
```

重基完整检查两份 canonical 头与条件未来允许转移图。它不修改真实 owner 当前状态、已付费用、总观察数或原绝对 deadline，也不签发原任务权限。尤其净索引是正负符号数之差，不能用它恢复总计数；改变先验通常改变 task identity。唯一冻结 CPU 资格含 16 原头、121 重基、2,357 项检查和 672 个独立穷举策略，原始结果与使用边界见[EXACT_REBASE_ZH.md](EXACT_REBASE_ZH.md)。

## 显式剩余观察额度

有限额度头将状态扩展为后验净位置 k 与剩余观察数 h，保存完整三角形的 Q/V/T/S 和反事实后继。H=0 时观察 Q 为 None，mask=false；只允许最优观察行消费符号，每次 h 严格减1。重基保留原行的 h，不提供额度覆盖参数。

```python
from fractions import Fraction as F
from tools.hcsn.binary_stopping_field_20261231.finite_observation import (
    FiniteObservationField, LoadedFiniteObservationHead,
    propose_finite_rebase, verify_finite_rebase,
)

finite_payload = FiniteObservationField(F(1, 2), F(3, 4), F(1, 64), 3).dumps()
finite_head = LoadedFiniteObservationHead(finite_payload)
current = finite_head.observe(finite_head.initial_state, "positive")
current = finite_head.observe(current, "negative")
assert finite_head.forward(current)["remaining"] == 1
proposal = propose_finite_rebase(finite_payload, current)
assert verify_finite_rebase(finite_payload, current, proposal.new_head, proposal.statement)
```

首次冻结CPU资格6,328项通过，53原头/536行，所有536旧行的条件未来均完成重基验证。原三步8态与新三角形10行按真实posterior+h对齐，V3=413/512不变；更大H带来的值变化不能称同预算改进。实际边界、459预期拒绝和完整原件见[有限额度结果](FINITE_OBSERVATION_RESULTS_ZH.md)，证明和真实owner接入合同见[理论](FINITE_OBSERVATION_THEORY_ZH.md)。

该模块不读真实owner历史；合法旧行仍可能被调用者回用。真实余额、已付费用、ACK/重试与原deadline必须另行绑定。新schema尚无HIA/native或生产采用，不能继承其他停止头的资格。

