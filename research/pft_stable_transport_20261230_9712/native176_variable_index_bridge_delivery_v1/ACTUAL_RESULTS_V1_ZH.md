# Native176 可变索引桥接：geometry 与合成 wire 控制实际结果

## 实际结论

Root 按冻结准入执行的唯一一次本地控制正常结束：**40/40 验证通过，其中16次返回、24次预期拒绝；66对闭球全部严格分离。** 打包产物为6272 B，SHA256为 `ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac`。此后仅读取和整理保存记录，没有重跑控制、数值构造或模型。

child 为 `CONTROLS_PASSED`；owner 为 `QUALIFICATION_COMPLETED`、exit0、unknown=false、errors为空；外层launcher也观察到owner exit0，没有强制终止。依据为[完整child结果](../native176_variable_index_bridge_controls_actual_v1/science/CONTROL_RESULTS_V1.json)、[owner回执](../native176_variable_index_bridge_controls_actual_v1/OWNER_RESULT_V1.json)、[Root保存记录检查](../native176_variable_index_bridge_controls_actual_v1/ROOT_SAVED_RESULT_CHECK_V1.json)与[外层观察](../native176_variable_index_bridge_controls_actual_v1_launcher.json)。

## 真正执行的范围

| 项目 | 保存记录 |
|---|---:|
| 顶层API尝试／返回／预期拒绝／验证 | 40／16／24／40 |
| child记录的断言数 | 4836 |
| 唯一有效geometry打包 | 1，generation=2 |
| 独立量化词数 | 1536 |
| 独立距离坐标数 | 8448，即66×128 |
| 完整分离证据 | 66对，均strictly_disjoint=true |
| 实际runner、Core、VM、ELF调用 | 全部0 |
| 模型、候选构造、权重RNE | 全部0 |

量化控制包括正负零、次正规数、ties-to-even、±256及越域/非有限拒绝。运输控制保留完整gen2与高32位非零generation请求，以及状态错误、计数、buffer身份和返回u64范围的合成返回/拒绝。所有原结果留在child JSON中。

两个CALL文件是完整合成请求；合成native回执明确不是实际runner日志。原ELF仅作固定字节身份输入，没有加载或执行。因此本次支持当前geometry格式及wire解析小控制，不是HIA与模型的真实联合前向资格。

## 字节与来源

原6528 B几何记录SHA256为 `031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d`。打包沿用原12中心、半径和1..12顺序，生成32 B头加12个520 B记录。没有解释F64系数来重构候选，没有改半径。

原18432 B候选、1536 B公共父行、22224 B已封存ELF作为身份输入完整保留。来源见[INPUT_ORIGIN](../native176_variable_index_bridge_controls_v1/INPUT_ORIGIN_V1.json)与[INPUT_PINS](../native176_variable_index_bridge_controls_v1/INPUT_PINS_V1.json)。输入字节复制不计为新模型、系数codec或路由执行。

执行前后15件冻结源/数据及Python解释器身份一致；原freeze为 `c57ac0abe6e414399f9c442dd1fa925b70013b5b6df3b992dd09ae20578b0266`。环境为CPython3.12.16，不替代后续真实ML软件合同。原SOURCE_ONLY冻结保持其历史原字节，实际结果另立目录。

## 成本与终态范围

| 观察层 | CPU秒 | wall秒 | 最大RSS KiB | 范围 |
|---|---:|---:|---:|---|
| 唯一控制child | 0.115376 | 0.136160684 | 14336 | owner的wait4包含child导入、控制及最终写入；拥有进程组确认已消失 |
| Root launcher外层观察 | 0.294802 | 0.367994175 | 24304 | 已wait的owner及其已wait后代，包含内层child，不能再加一次child CPU |

外层回执明确不覆盖未知逃逸后代，并排除其自身最终回执与launcher退出；wall字段本身为 `outer_prefix_wall_seconds`。owner另报prefix CPU/wall也截止于最终owner JSON、manifest编码/写入和stdout之前，不能与whole-child或外层观察重复相加。

冻结child限额为单CPU、CPU9/10秒、AS128 MiB；正常接纳期限15秒，清理共享额外5秒。本次未触发kill，完整stdout/stderr及终态保存。原OUTPUT_MANIFEST覆盖8件当时输出并排除自身；之后新增Root保存记录检查在本交付清单另列，不改原manifest。

## 留存与未完成边界

本包保留原bridge六件、独立static peer三件、控制准备原19件及Root launcher/admission两件、实际全部10件、外层三个launcher文件。另附本报告、完整交付清单和基于固定公开状态文件的建议补丁。各成员保留字节数、SHA256、Git blob身份；ZIP逐成员CRC/SHA核对。

打包时workspace剩余0 B，新报告首次目录创建失败；随后仅把新交付文件写到/tmp，并以Git与Library外部保全。原43件只读，不删除或迁移，不重跑科学。

本包不含未冻结indexed12联合源或任何私有NDU/成本稿。**152 forward的真实HIA索引—Runtime—模型联合验证仍为SOURCE_ONLY。** 既有Native176模型结果与Variable24机器资格各自保留，不能因合成wire通过就合并成已经完成的真实联合证据。

