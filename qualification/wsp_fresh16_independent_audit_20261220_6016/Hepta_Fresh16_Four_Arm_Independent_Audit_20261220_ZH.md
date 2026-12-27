# Fresh16 四臂独立审阅：冻结身份、实际输出与收益边界

**仅供 root 独立质量审阅。在当前 B49/Q 候选冻结前，不向候选构造 agent 回传 fresh 结果。**

日期：2026-12-20。本次只读既有记录，未调用模型、动态规划、优化器或随机数生成器。

## 结论

原四臂实验与预声明派生分析具有成功原件。完成包315个成员中的314个清单绑定内容文件全部通过独立大小和SHA核对；另从Library恢复实验前冻结包，68个内容成员与完成包逐字相同。11个源码、47个输入、四模型和分析计划均未在实验后更换。

四臂确实包含已独立验收的Q147 binary64点 accepted_lp（SHA 326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588）。但它在此次16个新模拟世界中，相对 reference 与R3均没有根效用增加。相对R3，仅一个OOD世界的一个动作改变，两个状态在两种law下各增加约0.01；全部32个配对world-law根差值仍精确为零。四条状态-law正增量来自同一世界的两个状态，不能当作四个独立成功样本。

相对冻结parent，三个编辑端点在IID的平均根效用下降，在OOD上升；三个编辑端点的根效用完全相同。因此此次结果不支持“已获得总体稳定收益优势”。设计集严格条件通过，不等于新世界起始收益已提高。此结论只描述本批次模拟，原quality_admission=false保持。

## 一、四端点与受控改动

| 臂 | 完整压缩模型字节 | SHA256 |
| --- | ---: | --- |
| parent | 162,370 | `f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd` |
| reference | 162,021 | `b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870` |
| r3 | 162,023 | `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff` |
| accepted_lp | 162,027 | `326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588` |

“包含最新F64点”指原独立固定点验证结果3fe8efae…48bb7中验收的确切点，不包含后来准备的其他候选，也不表示重新读取了正在训练的pocket4权重或做了FP32部署验证。原第一次LP仍accepted=false；同一冻结点之后经独立复核验收，才纳入四臂，没有把原超时改成成功。

四模型的非network数据（含core、表、confusion）相同。accepted_lp相对R3仅147个Q binary64字发生变化，w1/b1/Belief49及其余模型值一致。在全部6197状态，mass、bank、belief、logit及terminal Q实际输出逐字相同。本次核对64份NPZ的完整字段、F64 shape、有限值和mask，并核对24788行保存动作与保存Q的首个合法最大值规则；这没有执行新的Actor forward。

## 二、样本与计数

物理签名明确剔除id、packets、packet_sha256。已保存的16个提议均不在冻结4080历史签名中，无peer重复；实际每域前8个提议全部接受，没有补抽。一个131072字节熵带及全部世界在任何Actor forward前保存。本次没有重放RNG。

| 统计单位或原调用 | 实际数量 | 含义 |
| --- | ---: | --- |
| 新模拟世界 | 16 | IID 8、OOD 8 |
| 每domain-law样本量 | 8 | 独立分析单位为world |
| 配对world-law根记录 | 32 | 同一世界两种law相关 |
| 状态实例 | 6,197 | IID 3170、OOD 3027；不是样本量n |
| state-law实例 | 12,394 | 6197×2；不是独立实验数 |
| 原Actor forward | 24,788 | 6197×4臂 |
| 原law graph / Oracle | 32 / 32 | 每世界两种law |
| 原固定策略value pass | 128 | 16×2×4 |
| 原价值状态更新 | 49,576 | 6197×2×4 |
| 原全部continuation边 | 13,248 | 保存raw laws完整边成员 |
| 原主结果状态比较 | 99,152 | 四臂、两law、两baseline |
| 原派生LP-minus-R3差值 | 12,394 | 仅比较保存值 |
| 原backward / optimizer | 0 / 0 | 本次没有训练 |
| 此次审阅Actor / DP / RNG | 0 / 0 / 0 | 只解码、核对及汇总 |

learned law由冻结parent context构造，independent law来自原task；四臂共用两套law。“independent”是评价模型名称，不能将其算成另外16个独立世界。精确价值针对保存的有限浮点概率/奖励/费用字进行Fraction归一化与递推，不是对真实市场或连续底层数学模型的无误差证明。

## 三、根收益：全部端点

以下为模拟效用单位，不是交易收益率。reference、R3、accepted_lp的根效用在本批次相同。

| 域 / law | parent平均根效用 | 编辑臂平均根效用 | 相对parent平均差 | 正 / 负 / 相等世界 |
| --- | ---: | ---: | ---: | --- |
| iid / learned | 0.249471777304 | 0.201151290711 | -0.048320486593 | 1 / 2 / 5 |
| iid / independent | 0.268175114095 | 0.223564449982 | -0.044610664114 | 1 / 2 / 5 |
| ood / learned | 0.138710245777 | 0.142947126776 | +0.004236880998 | 2 / 0 / 6 |
| ood / independent | 0.147402539861 | 0.152942717433 | +0.005540177572 | 2 / 0 / 6 |

IID最差根差为learned −0.350304217270、independent −0.320575546298。OOD八个根虽无相对parent下降，仍不能证明普遍非退化，因为存在负值的非根状态且每域仅8个世界。协议未声明IID/OOD部署混合权重，本报告不任意合并成一个全局收益。

accepted_lp相对reference和R3的四个端点均为0正根、0负根、8相等根，均值与最差根差精确为零。

## 四、全状态增量与根结果分开

accepted_lp相对R3：IID每种law的3170状态全部相等；OOD每种law的3027状态中2正、0负、3025相等。两处状态来自同一个OOD世界，两个law下精确增量均为45035996273705/4503599627370496，约0.010000000000000009。每种law的OOD每世界状态均值再平均约5.952380952381e-6；按所有状态直接混合的描述性均值约6.607201850017e-6。分母不同，后者不能当作更多独立样本的显著性证据。

accepted_lp相对parent的负值状态数为IID learned 22、IID independent 23、OOD learned 10、OOD independent 10；对应最差状态差约−0.558485703032、−0.547850069534、−0.377019943355、−0.375428573996。不把这些相关law行当独立案例求和。Q-only对R3的零负增量不能掩盖整条编辑链相对parent的退化。

## 五、成本与真实终态

两个原supervisor均COMPLETE、exit0、无termination、禁止重试，且绑定正确的worker RESULT SHA。原主worker和分析worker的stdout/stderr四文件均为空；结果写在耐久文件。归档没有单独嵌入外层supervisor控制台stdout，未把结果JSON伪造为其原stdout。

| 原过程 | 完整child CPU | 原报告总CPU | 墙钟 | child峰值RSS |
| --- | ---: | ---: | ---: | ---: |
| 主四臂评估 | 18.159494000s | 20.435064896s | 29.282827442s | 89,649,152B |
| 预声明保存值分析 | 1.933852000s | 2.056592818s | 2.698000678s | 17,915,904B |

两个原total字段相加为CPU 22.491657714s、墙钟31.980828120s。total CPU在文件/结果统计前采样，supervisor component稍后采样；用四个较晚component相加为22.520089883s，差0.028432169s。完整监督源码解释了这个取样顺序，不应强行改写为同一时间点的数字。

这不是整个研发成本。冻结决策另保留原LP墙钟137.272825322s、同点独立复核183.268304885s，合计320.541130207s；此前累计NDU科学墙钟756.851031525s。原失败及其耗时没有被覆盖。
此次保存输出核对CPU 2.780055309s、墙钟2.807520310s、峰值RSS 41,533,440B；与原科研成本分开，0模型/DP/RNG。

## 六、结论边界与盲态管理

- 此数据支持明确Q147 F64点已进入冻结四臂评估，支持本样本的零根增量、小范围状态改进及IID相对parent退化。
- 不支持模型已提高真实/未来市场收益、FP32转换或HIA部署已合格、NDU全局最优，原quality_admission=false保持。
- 四臂没有此次按匹配算力预算重新梯度训练的对照，不能宣称直接编辑普遍优于训练。
- 每域只有8个world，状态和两law相关；没有预声明显著性检验，本审阅不追加选择性p值或重选比较。
- 本次不据fresh结果重新选择参数、状态、目标或分支；结果仅向root报告。
- 原数值运行时镜像仅有pin/profile记录，二进制本体未嵌入两包，本次没有宣称从该包独立复核所有运行时镜像，也未用本机替代版本重复模型。

## 七、完整来源与可复核原件

原完成包5320126B，SHA `532445ac35cde2e181a072a9b8962a7b5758b56ae1c2f0bdf1bd15548e47c089`；原冻结包1317636B，SHA `863f009d5de677cec9d28b6ff7d5816a19eb22831570ae4937ed03d11f688be1`。两原包均由官方Library helper按固定文件身份恢复。

下表路径为完成包成员；统计、范围与成本均能回到这些原件以及各world原值。

| 来源 | 字节 | SHA256 |
| --- | ---: | --- |
| `event/preparation/PROTOCOL_FROZEN_R4.json` | 6,121 | `27cfaafa504e1f8b2f084b954a037145c159ad27cabe69394bc63afa0f1e0084` |
| `event/preparation/FINAL_CANDIDATE_DECISION_R4_BOUND.private.json` | 5,529 | `179101c57fe5f4aabdccec4629fd88e049a1de7d29e63255dc79e8c7e590809d` |
| `dependencies/persistent_r3/inputs/admission/INDEPENDENT_FIXED_CANDIDATE_VERIFICATION_RESULT.json` | 6,836 | `3fe8efaef46f0dd7481bbb1350fe3cca1d2f52ea67bf3fdc441f7d788dc48bb7` |
| `event/run/RESULT.json` | 27,703 | `da84a77da0ebfe4a90d5bc1f6ad3df42879e4de0678ed217a90fc457d9b1f76d` |
| `event/analysis_lp_minus_r3/RESULT.json` | 15,772 | `743743bd0f2d737b44e7785277ab77f41181f221b2f36fc49e47f674d2bbc7d8` |
| `event/SUPERVISOR_RESULT.json` | 630 | `28de4c58209083216acf9e3a10f9dfa369894af5db0e061b487a783d26b02856` |
| `event/ANALYSIS_SUPERVISOR_RESULT.json` | 736 | `b09045d31a26d0e251e4ec52767a7f92e95c10a2afd70f71404ab07c138f6a80` |

本次核对结果和代码：

- `INDEPENDENT_SAVED_OUTPUT_AUDIT.json`：26,409B，SHA `e9855a15abb3c787baa74e159f587e5c3d50cbc54739bdd49f2bb774409d55d2`。
- `audit_saved_fresh16.py`：26,648B，SHA `ec21340d3c982a3c81332e768a337e9a027aee7a928d962e4f1d058f0c605931`。
- `PRELAUNCH_BYTE_EQUALITY_AUDIT.json`：13,740B，SHA `4c6040e1e6ebc8689cde1d827afd19a9278dcbf140c5d31fda4d96407aee7d63`。
- `verify_frozen_overlap.py`：2,034B，SHA `cc2fce11f902574b9cf44b22f8e774f9587c4e64a36ab8ad78a68fae649dbf0b`。

私有审阅包保留两个原ZIP、完整核对源、机器可读结论、原工具终态与逐成员SHA。原旧收益结果没有重写；本次审阅只是独立复核。
