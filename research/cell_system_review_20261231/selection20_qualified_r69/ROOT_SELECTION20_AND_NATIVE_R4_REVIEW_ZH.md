# R69：产物选择接线晋升与 prior native78 后继

会话日期采用 2026-12-31（America/New_York）；原 GitHub UTC 时间保留原值。本记录延续全仓 Cell / HIA 审计。它分别报告已经完成的结构资格、据此安装的源码，以及尚待执行的数值资格。

## 1. 已接受的 Selection20 原件

原控制提交为 `d1a7deae5b5f58eca774312c1516089a1336ea5e`，run `53310246382`、job `165095553010`、attempt 1。原 GitHub job 的全部步骤与 artifact 上传成功。artifact `18470843179` 为 24,515,597 B，SHA-256 `e3193b8efb1622d0b4302f201a069285164b251cf84031a1bd204e4d2cb53343`；131 个成员的完整正文、长度与 CRC 均已读取。总原始成员正文 101,614,371 B。

十三条原命令均退出 0：四个工具版本、初次格式化、完整 Cargo metadata、scoped fix、末次格式化、格式检查、scoped Clippy、普通库构建、完整测试发现和指定测试执行。原命令的 argv、完整 stdout/stderr、原直接子进程身份、退出前持有的 zombie leader、同组无存活后代及最终 reap 均已核对。原 outer 246.418147628 秒，资格阶段 245.026916207 秒；outer 返回 0，原 cgroup 已关闭并观测为空。未把进程组观察外推为任意后代逃逸隔离。

原测试清单包含 185 项，其中本次精确选择 20 项、通过 20 项，失败 0、ignored 0；另 165 项由该固定表达式过滤。JUnit、二十条 PASS 身份和 Nextest summary 一致，summary 用时 0.118 秒。二十项由新增产物 join 五项、原 selection 三项、原 artifact-provider 五项、时间单位四项和原 structural-comparison 三项组成。不能把未选择的 165 项写成已经测试。

原测试 ELF 为 7,922,800 B，SHA-256 `f344f7de4e53c8344fd5bfc487af3946699abbdafc21770988f6efee56f9c8f8`。它在测试前完整归档，测试后重核相同；内层两成员 ZIP 为 2,176,566 B，SHA-256 `7a061c06d01467df9e56658547e3e2f15769f64216032513a2db0bd8b25a42bd`。普通 featureless 库构建另有自身产品身份，未冒充同一个测试 ELF。

根独立 reader R1 实际退出 0，8.520181285 秒。它只读取保存件，不导入候选、不重新编译或执行测试。JSON 键与文件身份核对总数不是新科学样本。reader R0 先因自身统一删除父像 mode 字段的错误拒绝第三份已带 mode 的父像；原源码与拒绝记录保留。R1 对父像按明确的 `100644` 模式核对；没有放宽文件模式，也没有重跑原 CI。

## 2. 本次晋升的五份实际受测源码

固定生产母本为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。完整 source baseline 为 58,632 件，加入两件新源后为 58,634 件。三个原父本、五个初始覆盖正文、三个格式阶段的五个完整正文和完整源码清单均已独立核对。所有范围外源码身份和全部模式保持。

初次与末次 formatter 没有新增变化。scoped fix 只把 `structural_comparison_tests.rs` 两处最后一次使用时的 `.clone()` 改为直接 move：`observed.clone()` → `observed`、`plan.clone()` → `plan`。后续没有再次使用被移走的值，断言、签名消息、数据与拒绝条件都保持。完整原补丁 777 B 已保留。最终五源 capsule 为 126,067 B，Git blob `bd540027694440a98f48a8027c4f70a853ac69f9`，SHA-256 `273011f09abeb3f36a2dcdea265cedfd23372e8e80235d0465a5cee1c379f1c4`。

本次安装这些实际末态：

| 源文件 | 作用 |
| --- | --- |
| `hepta-intelligence-eval/src/lib.rs` | 导出不透明产物绑定 selection 与唯一 join 入口 |
| `hepta-intelligence-eval/src/self_evolution_selection.rs` | 接入私有 artifact binding 模块，保持原准入实现 |
| `hepta-intelligence-eval/src/self_evolution_artifact.rs` | 将原 selection 与私有 ProductArtifactEvaluationPlan 的同一冻结估计对象连接 |
| `hepta-intelligence-eval/src/self_evolution_artifact_tests.rs` | 五个内容、顺序、运行适配器、到期和 scope 拒绝回归 |
| `hepta-intelligence-eval/src/structural_comparison_tests.rs` | 原三回归的两处冗余 clone 修复 |

源码兼容性检查起点为 `6b310df5e36154146468d0ee2351ad34fa7842e6`；随后保留三次并发研究提交，先核对至 `7494b6a970a786dfdb3bd59a2c8640e047fd9077`。新增十七路径均在独立 research 目录。随后 `9b3a4966458a0c75fb08328d5757b4a04a322d70` 又更新 CURRENT 与三份 NDU 文档；已对完整 CURRENT 做三方合并并保留并发内容，生产依赖没有变化。三份当前父源逐字等于原母本，两新增路径仍不存在。还读取了保存的 Cargo 解析图，并对完整、未截断的 Git tree 逐级核对：所有九个保守本地依赖目录树、Cargo manifest/lock、构建配置与根 scripts 树保持；整个 codex-rs 的直接树变化仅为无依赖关系的 `hepta-cell-roles`。Git compare 的 300 文件上限没有被当作完整差异清单。

功能上，这关闭了“合法 selection 能否对应另一份候选或另一套执行计划”的接线缺口。join 必须消费原不透明 selection 和原私有 artifact plan，绑定完整候选与基线内容、代数、原 frozen plan、objective、dataset；runtime、adapter、长度和顺序由原 plan digest 一同约束。消费者仍须使用新的 Unix 微秒采样和 live trust 再核验。这个对象不发行 worker、CURRENT、任务使用、Gaussian genesis 或 route 权限；其五项新增测试使用明确的结构夹具，不能证明真实纵向模型收益。

## 3. native78 R4 的最小独立控制修订

R3 原 run `53306869636` 保持失败：assemble 1、verify 1，emit/compile/link/native 均为 0。首错是控制层误要求 `scalar_entrypoints` 为空。根已阅读全文核对固定官方 `dc7c2d68440cc030426054e19665b6f20a85290a` 的汇编器、VerifiedProgram、发射/编译、borrowed ABI、ELF 检查与 loader 源码。

该 Core 没有显式 `exports` 字段，因此官方规则自动导出全部纯标量参数/返回函数，共十个。R4 明确接受十标量加 `f0` 的十一完整 ELF 导出，唯一 borrowed 导出仍为 `(("f0", 21073),)`。不能加空 `exports()` 来绕过事实：固定 borrowed ABI 对显式 exports 另有拒绝约束。

第二项源码问题是旧 build wrapper 不暴露 `parent_death_guard`，而原验收要求链接器父进程死亡保护。R4 通过受支持的官方 `verify_program → emit_program_machine → compile_program_machine(parent_death_guard=True)` 接口执行，保留编译器内部的再发射和完整 ELF 核对。预计 assemble 1、build 0、emit 2、compile 1、verify 6；六次 verify 分别来自 assembly 一次、report/normalization 两次、显式 verify 一次与两次 emit 各一次。原两份 GNU ld 完整输出、退出码和保护 profile 继续要求。

原 51 件控制中 45 件逐字不变，六件改变（含 manifest），另增三个 R4 说明/协议/来源件，共 54 件运行 capsule；workflow 在独立路径。所有 prototype、四份 inputs、完整 Core、78 次逐记录循环、原缓冲区/redzone 比较、launcher、held service、collector 和资源限额不变。根已核全部 61 个交付载荷正文与 Git 身份，并逐项比较原 R3 封存件。六份补充审查件放在独立 review 目录，不混入运行 capsule 的封闭 namespace。

本次发布 R4 的新 workflow 和原文冻结输入，marker 为 `[PRIOR-NATIVE-R4-ONCE]`；这是一项有独立身份的首次后继资格。发布前编译/native 调用仍是 0。未来只有该次完整执行、全部缓冲区和原终态实际通过，才能将 finite native78 标为完成；它也不等于正式 B3 或业务 owner 采用。

## 4. ACT preparation R1 的实际拒绝

ACT preparation 原 run `53310246420` 在前十四阶段完成输入、原父像、23 源覆盖、3546 编译器文件、V8 和 Cargo 准备。第十五阶段在 stdlib 盘点的 `regular && size <= remaining192MiB` 合取守卫失败。原实现没有保存触发 path/stat/已用额度/部分清单，因此从原件不能确定是类型还是额度，更不能虚构失败文件名。

原 B3、Rust、ACT、forecast 和 owner 调用均为 0。collector 的 `failure` 与 `custody_error` 都是 null，已完整封装原 150 个 payload、77 个发布输入和内外 ZIP；collector 退出 1 是完整资格未满足时的正确拒绝。该原失败已私密保管。后继保留普通文件、稳定身份、O_NOFOLLOW、4096 件和 192 MiB 额度，只先补拒绝前的可诊断记录；本次不把准备完成写成 B3 成功。

## 5. 继续推进的闭合顺序

Selection20 的固定结构资格与五源接线已可晋升。其后继续真实公共入口的 selected-input 生命周期回归、prior worker32 的原 owner 派发/完整回复、migration48 原 R1 的 52 项测试和完整末态，以及 Linux clock4 的真实 OS 时钟域测试。可信选择、CURRENT、时钟、worker、迁移结果和 durable journal 各自保留来源边界，再接到同一真实任务。

RSI 的研究目标仍是让独立选择后的新参数在不同未来任务被真实消费，计入编辑、迁移、推理、通信、验证和失败的全部成本，再检验净收益与多代改进器效率。当前的工程闭合为这一实验提供可执行接面；测试数量、目录数量或编译通过不能替代该研究结果。

## 6. 同步主线新增研究结果

根已全文读取并发主线的 FUTURE 恢复报告和 Colab image import v2 报告，未重新计算它们的原科学数据。三个原 FUTURE 缺失文件已由固定21/7/6 captures、136帧的原顺序恢复，共417,792B，三份原SHA全部一致；原输入缺失这一项已关闭。恢复未运行模型、训练或新质量评分，已有开发划分仍不得重新称为独立测试。

Colab image import v2 原通路已完成并正常release，四份原输入424,592B、22个原参数张量及68,592个FP64词身份一致。Python3.13.18/Torch2.14.1/NumPy2.4.6与历史环境不同，实际只做import/identity，模型构建/forward/loss/NDU均0；后继真实image-only重构须保存新预测与两种损失，不能补造未保存的历史NumPy数组。这使当前cloud通路可用性与数值等价性有了明确区分。原件来源：[FUTURE恢复](../../ndu_portfolio_continuation_20261229/content_conditional_control_20270101/video_future_recovery_20270102/ACTUAL_READOUT_ZH.md)、[Colab import v2](../../ndu_portfolio_continuation_20261229/image_law_reconstruction_20270102/import_probe_v2/README_ZH.md)。
