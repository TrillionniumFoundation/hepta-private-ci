# 原177世界 R3/E6 两law包络：原件来源与语义审计

## 结论与本次边界

后继包络规划需要的原件已经全部定位并逐SHA闭合。没有新增Actor、forward、梯度、DP、Bellman行替代、law归一化、Fraction解析、原生调用或候选选择。所有世界输入和价值向量仍作为不透明的原压缩字节处理；本次没有扫描状态数值来决定后继实验。

输入覆盖177个既有世界、76,984个状态：old33为33世界/13,452状态，文件名带fresh5的部分实际为16个已曝光世界/7,140状态，exposed128为128世界/56,392状态。扩展部分原顺序为64 IID加64 OOD。这些全部已曝光，未读取Fresh6。

本次把177份原世界输入、531份R3动作及两law价值、531份E6动作及两law价值恢复为1,239个原字文件，总4,400,322 B。另完整核对414个原输入成员10,727,823 B，以及旧tar中708份R3动作/两law价值/forward原件31,819,936 B。校验forward仅作原SHA匹配，未解释任何浮点词。

## 可恢复的原始来源

| 角色 | 原完整归档 | 字节数 | SHA256 |
| --- | --- | ---: | --- |
| 旧三臂准备 | Hepta_Q147_Fixed177_Actor_Value_Frozen_Preparation_20261220.private.zip | 9,764,944 | 4dccf0cdffcaaf26db8879ddb9fcbf18179da9f9dd8169595cbb5949e2c2a135 |
| 其内原输入包 | INPUTS_FROZEN.zip | 9,645,767 | eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67 |
| 旧三臂实际全raw | Hepta_Fixed177_Complete_Original_Results_20261220.private.tar.xz | 14,585,276 | 5ac814cec5b5787d5507f1a370073467d17d72f3633a77bd461c3d8ada0fa291 |
| E6实际全raw | Hepta_Sole_E6_Fixed177_Complete_Original_OUTPUTS_20261220.private.zip | 32,723,568 | 9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe |
| E6实际准备 | Hepta_Sole_Support1_Fixed177_With_H48_Frozen_Preparation_20261220.private.zip | 471,065 | 3a27b1edf56ff816943e9f245d43a148bc4ac9c5642450fb6b348da6f6764a58 |

这些归档原有Library身份保留在ARCHIVE_SOURCES.json。旧完整准备为libfile_fde3_f-5030163fc9808191b66a14ae3462d047_8da960a3c0b48191a74898256d846263；旧全raw为libfile_fde3_f-b9618be1c25481918d94bcd48d0fa48c_8da960a3c0b48191a74898256d846263；E6全raw为libfile_fde3_f-b3b463228e248191b9cdd24172be2769_8da960a3c0b48191a74898256d846263。没有重新保存或替换这三个已保全归档。

## 输入到实际结果的绑定

原INPUT_BYTES_BINDING与AI395实际绑定仅bundle物理路径不同，完整414成员及模型、来源、case顺序相同。实际AI395绑定267,486 B / eb3bc9b9e79bd6a9e49538a7683a68e7eb6c2e516e2b0da89abc94e4b1f80020，同时被E6协议与实际INTENT引用。

E6的原协议10,731 B / 436e4600e7549001c39ef023b7a8753a3532cd1b5e5d3f68d6307abf494b3fa2，明确引用旧三臂的RESULT、PROCESS_RECEIPT、数值profile。旧RESULT506,562 B / c82f15dcb4d065002d2a0dc8584abbe0915e745b9354c567737336c92511151d；旧PROCESS975,046 B / 57e1f03b376e34364b89e171adc78847b61bbb0398ee97eddc05da3ae5a41c81。两次实际parent、entry、scientific终态均已按原文件互相绑定，success、scientific_completed及collection_complete成立，错误列表为空。

逐世界读取的SAVED_BASELINE_PINS每份包含旧三臂12个输出原pin。全177份均匹配旧RESULT的完成产物表；本次从旧tar实际核对R3的动作、两套VALUES及forward共708件。E6的H48_IDENTITY同时绑定同一world输入SHA、case ID、ordinal、states和“original raw states list index”；未用不同平台或历史hidden向量代替它。

本次需要的R3基线是该完成三臂运行的reference_r3_ACTIONS.u8和reference_r3_{law}_VALUES.json.gz。原INPUTS_FROZEN.zip中的R3_FORWARD.npz、R3_VALUES.json.gz属于更早历史比较输入，不能因为名称类似而替换当前基线。

## 世界、动作与law的准确语义

原freeze_support_bytes.py与support_contract.py直接保存/验证每世界输入的五个顶层字段：states、masks、public、root、raw_laws。raw_laws恰含independent和learned。每世界原root为0，状态顺序固定，合法mask是六个bool；没有通过新模型重建mask、图或law。

三个source group的joint_deploy.py、joint_task.py、legacy_task.py在原准备中已有完整原字相等门，但这不表示三组law父模型或生成版本相同。原包保留OLD_INPUT_MANIFEST、OLD_INPUT_CATALOG、EXPOSED16_PARENT_TEMPLATE、EXPOSED128_PARENT、EXPOSED128协议和结果来源。后继必须分别消费每世界的两份已冻结raw law，不能把所有世界替成一个新生成law，也不能称其为E6自身部署law。

frozen_value_core.py为4,912 B / b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。其逐字语义如下：

- 终止动作是0、4、5，价值直接取该law的terminal_rewards[state][action]。
- 延续动作1、2、3取raw edges[state][action-1]，原边保存概率、child和fee。
- 概率、fee和reward先按原JSON解码的F64值转Fraction；不是把十进制拼写直接当精确十进制有理数。每合法延续行再以原F64概率的精确总和归一化。
- child严格满足state < child，且tick增加1；每原合法延续行有1至64条边，概率和严格正，概率与fee非负。
- 延续价值为sum p*(V[child]-fee)。如果后继把fee吸入奖励，仍须保持这一精确相同算子，终止动作不能人为添吸收自环。

上述内容是原源码审阅，不是本次重新执行638或全177 Bellman验证。后继若需要实际包络数值或省略分支证明，须在独立冻结合同中计入所调用的解析、归一化和边运算。

## 可直接复用的定位文件

- ALL177_REQUIRED_INPUT_LOCATORS.private.json：原177完整顺序，逐world输入、R3动作/两law VALUES、E6动作/两law VALUES的归档member、长度、SHA与恢复路径。
- RECOVERED_ESSENTIAL_FILE_PINS.private.json：1,239个恢复件完整pin，当前可用恢复路径在任务自有/tmp目录。全部原件另收入本次私有支持包保全Library；workspace只留来源与控制元数据，不能把/tmp缓存本身称为持久保存。
- ORIGINAL_LAW_PROVENANCE_LOCATORS.private.json：三个来源组的原law父来源工件及完整模型pin。
- SOURCE_AND_CONTROL_ORIGINAL_PINS.json：本轮实际静读producer、完整控制收据和绑定来源。
- RESULT_SOURCE_AND_BYTE_AUDIT.json：本次原字检查结果；所有新科学调用计数均为0。

原压缩文件本身已被byte-only解包恢复。后继worker可以只读它们，但不能把本次定位/哈希检查当作包络求值或新策略资格。

## 对后继两父包络合同的限制

两父固定为完成的R3与E6，原动作、价值、合法mask、root和每world两law必须一起绑定。既有有限DAG和精确Bellman语义允许后继采用固定的lazy证明分支；本次没有计算任何Delta符号、Gamma、动作交集、根闭包或新计划。省略行应记录其证明分支，不伪造未计算的Gamma数值。

在两父动作充分集合里发生冲突，只能否定该集合内的动作选择，不能否定所有满足价值floor的策略；root已在修订稿加入第三动作反例。即使某个抽象策略对每状态的两law价值不降，也仍须另核同一共享参数可实现性、真实Actor动作、候选自身law及NDU费用/风险/容量目标。本次不撤销原177观察到的任何拒绝，也不提供新部署资格。

## 本次留存操作

正常Library downloader初次只因destination误用绝对路径在请求校验时退出，未发生文件传输；改为任务目录下相对路径后完整下载成功，原请求/错误工具结果保留。之后只做哈希、归档读取、原字复制与来源检查，无目标source import或求值。所有原已保全Library身份不变。

后续workspace复制前检查观察到可用14,327,808 B，未满足预设16 MiB余量；断言发生在任何复制之前，目标目录不存在。完整4,400,322 B选定输入继续留在已核/tmp原字副本，支持包从该副本直接归档并保存Library，不降低科学执行门或删除他人文件。
