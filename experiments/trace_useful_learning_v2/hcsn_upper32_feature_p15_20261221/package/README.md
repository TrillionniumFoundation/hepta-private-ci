# P15 可观测特征增广：恢复复现结果与完整证据

**已实际完成两个相同科学计算事件；本包完整保存 run-2。** run-1 曾成功退出，但执行器重连后其 /tmp 科学输出没有保留下来，不能声称恢复了原字节。run-2 是收到明确恢复授权后的独立标识复现，使用相同数据、算法和运行时文件。它不是新样本或独立确认实验。

## 结论分三层

四个 Cell 的 P15 无约束候选均通过精确有理数比较 U_new<L_old，说明相对于固定八维设计确实存在新增表达能力，不能用正则目标下降单独冒充这一结论。但这四个无约束候选都不满足原 gain floor，因此不是原受限 Cell 可安装改善的证据。

在保留 gain floor、固定同一个原研究 anchor/尺度/λ 的 ridge 问题中，四个增广候选都精确降低 J，MSE也下降；但四个都没有达到 U_new<L_old。这里比较的是两个所产生的可行 ridge 候选，不能由“0/4”反推出全部合法P15模型都无法更好。

四个 Cell 的 bit-exact 可观测混叠下界都严格为正。任何只依赖同样八列观察字节、固定模型状态的确定性非线性特征，都无法消除这些组内误差。±0分开使此分组是保守细分。实际组成员完整保留；不能仅凭2529=2560−31就宣称32个初始行发生碰撞。

| Cell | 旧八维 SSE 严格下界 L | P15 无约束 SSE U | 无约束 gain 合法 | 合法旧 ridge SSE | 合法 P15 ridge SSE | 正 alias SSE 下界 |
|---|---:|---:|:---:|---:|---:|---:|
| 4 | 18.517344387850617 | 15.593340424695239 | 否 | 20.197501549730294 | 20.160650549051578 | 0.29929327688687674 |
| 5 | 222.32024855738777 | 137.4178833319775 | 否 | 272.9651052968852 | 270.41172987934493 | 1.5311574095854321 |
| 6 | 97.22281041254914 | 74.08326699211798 | 否 | 107.36354883536202 | 107.14365321021744 | 0.7678778287680557 |
| 7 | 77.4853830490822 | 59.32620266265634 | 否 | 86.31337160425835 | 86.0452771011534 | 0.08785899186358698 |

表中是原分数的binary64显示。严格比较依据 [REPORT.json](source/execution-v2/REPORT.json) 和各 Cell 的 EXACT_OBJECTIVES.json 中完整分数，不以显示值替代证明。

合法 P15 ridge 的 J 下降依次为 1.0159957627288923e-5、6.821749408361606e-4、7.159450081240922e-5、6.260758951584181e-5，均有精确正分数。旧、新的选中 mask 均为0；其余 faces 未删除。[CANDIDATES.json](source/execution-v2/CANDIDATES.json) 保存全部32个face记录。

## 完成范围与实际成本

run-2 实际 exit0、88/88 checks、0 errors。独立读回核验44个输出文件、12个NPZ、344个数组的shape/dtype/raw SHA，raw数组8,237,844B；52个前后source/runtime pins逐字一致。实际输出总18,299,271B，低于32MiB。

| 事件 | launcher wall秒 | child CPU秒 | child maxRSS KiB | 产物状态 |
|---|---:|---:|---:|---|
| run-1，session1878 | 6.3010360920015955 | 5.830834 | 67932 | 成功终态/已读摘要保留；原科学输出未保留 |
| run-2，session27632 | 5.812629575004394 | 5.641071 | 67956 | 本包完整保存并独立读回 |
| 两次合计 | 12.11366566700599 | 11.471905 | 不相加 | 同一数据集重复计算两次 |

launcher本身CPU分别0.466722915与0.173962639秒，另计于child成本之外。run-2完整读回另用wall0.30487258799985284秒、CPU0.29867171秒。恢复、解包、传输和封包成本单独记录，不将重复科学计算成本抹去。

每轮真正完成4 QR、4 SVD、16旧块Cholesky、16 Schur Cholesky、272 RHS、544三角sweeps，另4次投影R回代。两轮这些工作均实际发生。每轮还有153,600新特征乘法、2,826,240 Gram乘积项、全部32 face的1,269,760预测乘积项，以及634,880精确残差乘积项。完整语义计数见 [COUNTS.json](source/execution-v2/COUNTS.json)；它不冒称硬件FLOP测量。

两轮都没有native模型/轨迹/law、body VJP/JVP、目标重生成、安装/采用、任务CE、新独立验证或云科学请求。真实回归与特征构造成本并非零。没有新profile的可执行自由前向/旧任务保护证明，也没有普遍BP优势结论。

## 文件与身份

- [RECOVERY_PROTOCOL_V2.md](RECOVERY_PROTOCOL_V2.md)：原结果保留缺口、恢复授权范围、全部不变条件和资源规则。
- [RESTORE_ORIGINALS_RESULT.json](RESTORE_ORIGINALS_RESULT.json)：main两原归档全部成员及7个Python/NumPy/BLAS运行时pin的真实核验。
- [原理论、协议与数据](original-theory-v1/README.md)：原字保存，含全部实际2560×8设计/目标、原证明、原源码与原REGRESSION。
- [原实现冻结](original-implementation-v1/FREEZE.json)：b6ef66ea4d4080635a7d1c0bfe45cf6307f2806f338b7906bd8c311de33cc5ee。
- [恢复实现冻结](source/FREEZE.json)：9213ca13369ecc0f8dba7dbb3499a910a7f6beaeeabfe71a74a1b4142b70127e。
- [完整五处适配差异](source/SOURCE_PATH_IDENTITY_DIFF.patch) 与 [AST核验](source/RECOVERY_AST_EQUIVALENCE.json)：只改路径/新事件标识，全部29+5函数体保持相同。
- [run-1缺失事件原记录](incident-run1/ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json) 与 [已读摘要](incident-run1/RUN1_CAPTURED_SUMMARY.json)：不伪造原REPORT SHA或数组一致性。
- [run-2真实终态](source/execution-v2/LAUNCH_RESULT.json)、[全部输出manifest](source/execution-v2/ALL_OUTPUT_MANIFEST.json)、[独立读回](READBACK_RUN2_RESULT.json)。
- [原生工具回执](EXECUTION_AND_RESTORE_TOOL_RECEIPTS.json)：两个阶段的真实恢复读取、启动、终态与读回。

来源路径和执行目录被显式绑定；本包是完整审计输入及源码，不宣称复制到任意目录就能绕过身份检查执行。再次运行需要明确的新事件和路径适配。

下一项只读工作是定位全部正alias组与真实同步时序，再提出合法上下文/初始化/消息调度的新profile方案；sample ID、target或未来信息不允许充当新特征。本包未执行任何该类新native实验。
