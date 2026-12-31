# Hepta 固定主线 325d0835：完整目录及新增消费能力审阅

## 1. 固定身份与审计范围

本报告固定 `325d08350a779e25d7b0089fd6dd7ace603ce958`，root tree 为 `4a30161eae3be10463fd4e60a0b14702ad7140c8`，commit 时间为 2026-12-31 20:52:54 UTC。比较基点是已完整核验的 `79313c58a6dddcc25b03d75fa4f9ce24b2ecb639` / tree `b58eb14d1a66c7bbf61c1a2731632eb800c87c6c`。这些是两个不可变快照，不将其称为之后时刻的最新 main。

本轮新增的是目录身份复核及源码/资格只读审阅，**0 次模型、HIA、Rust 测试或科学重跑**。下文的 71、80、159、115 等运行数字归属于上游已保存的独立任务，不计作本代理本轮执行。

| 完整目录指标 | 325d 固定值 |
|---|---:|
| 全部 entries | 47,375 |
| blob 文件对象 | 40,807 |
| 非 root tree / 含 root tree | 6,568 / 6,569 |
| Git 声明 blob bytes 总和 | 981,639,138 |
| 新成功目录 API 查询 | 45，全部 truncated=false |
| 复用旧快照完全相同的子树 | 670 |
| 改变的 blob | 399 = 381 新增 + 18 修改；0 删除 |
| 改变 blob 的顶级分布 | codex-rs 34；research 90；tools 275 |

完整列表没有重复路径或父目录缺口。使用 Git 原始 tree 编码、树名排序、mode 和子对象身份重新计算全部 6,569 个 tree SHA1，逐件匹配并重建上述 root。该操作是对象功能完整性校验。旧 gzip 先按 SHA256 `88289882516187554fd7c7eb9723936e046fb91fdcc53457a548203a49523a7f` 核验，未修改旧库存。

`HEPTA_REPOSITORY_INVENTORY_325d0835.json.gz` 为 1,801,012 字节，SHA256 `69084f014430b32f46798804abb4601a0e32f25824f354b543dd36c8da5285bd`。查询输入、复用映射、全部 tree 重算证据、399 文件差量和重建脚本一并保存。这种目录覆盖不能代替对四万余文件逐行语义审计。

本轮另取 79 份固定提交文件，逐份重新计算 Git blob SHA1、UTF8 字节数及 SHA256，与完整库存及 API 返回的 blob 身份相符。语义审阅集中在 17 份完整实现、actor 选定分派块、相关报告/资格；其余明确只做字节身份核对。逐文件范围在 `SOURCE_REVIEW_SCOPE.json`，原文在 `upstream/`。

## 2. 已新增实际 ordinary worker 参数消费，范围是固定数值策略

### 2.1 九态停止头查询

现有普通可执行文件新增显式 profile：

`hepta-infer-worker --profile hcsn-lattice-query --query-config ABSOLUTE_JSON --query-config-digest SHA256 --state 0..8`

实际调用链是 `bin/hepta-infer-worker.rs` → `native_cli_lattice.rs` → 现有 shared process bootstrap / 实际 Agentd activation 与 Fleet readiness → `lattice_query::query_registered_lattice_v1` → 同 actor 的 `LoadLattice/PredictLattice` → `PublishedHcsnLatticeModelV1` → 已登记的完整参数字节及 `HcsnLatticeStoppingHeadV1::query`。这已经是被普通 CLI 调用的 consumer，不是孤立导出 API。

读取必须绑定规范绝对路径、非零摘要、有界且无 symlink/多硬链接的文件；manifest、registry snapshot、payload 分别有 pin。加载只接受 Model/Parameters、DatasetIndependent、空 source datasets、完整 numerical/runtime/device/objective/domain/normalization/authoring/theory 身份。每次消费重检 CURRENT、manifest、trust、owner readiness、时钟与 Fleet；失败销毁缓存，恢复旧磁盘字节不能恢复旧 handle。输出始终 deny_all，纯 advance 不认证观察发生。

其上游原资格为 **71 passed / 821 skipped，4 binaries**。真实 CLI 测试释放原 fixture owners/锁后启动独立 source-built worker，实际提升 Fleet，返回原 HEAD state 3 / action 2 / value 1965/2240 / expected observations 195/35；provider 请求为空、learning ledger/witness 原字节不变。签名及既存 ACK 明确是合成测试 authority。

必须区分版本：早期 lattice SOURCE_MANIFEST 24 项中，当前 cut 仅 **10 项仍相同，14 项已由后续 stopping-pair 源码演进**。71 项属于其历史受测源码，不能直接贴到当前全树。后续覆盖见下一节。

来源：[lattice README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/hcsn_lattice_consumption_20261231/README.md)及其 SOURCE_MANIFEST；实际实现与 CLI test 原件保存在本包 upstream。

### 2.2 同 owner 两个真实参数头比较

新 `hcsn-stopping-comparison` profile 分别加载九态无限停止策略和带观察次数的八态三次观察策略。actor 在一次同步比较中移出两份 resident，重检同一个原生时钟下的完整 owner/current 条件与同 objective，再作精确分数比较；失败不会把移出的缓存重新放回。

两者固定同一二元隐状态、条件 IID 正确率 3/4、hazard=0、正确终止奖励 1、每观察成本 1/64，目标是完整 episode return。三次观察限制的是 baseline policy，并未更换评估目标。对应 value 为：

- baseline：413/512，期望观察 19/8；
- candidate：393/448，期望观察 39/7；
- 同 supplied-law 差值：253/3584。

这些是显式理想观察律下的精确值，不是自然任务统计改善。baseline 观察次数属于状态身份，不能把相同 belief 的不同时间状态合并。

上游后续资格 **80 passed / 820 skipped，4 binaries**，nextest `7dfbb70a-73cf-4b04-b4a2-b1e7f83ba3f1`。真实 ordinary CLI + colocated Agentd 测试同时消费 candidate Model 与 baseline Parameters，未请求模型 provider、未写新 learning 记录。参数载荷摘要分别为 `e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6` 和 `15cd567711ca98e3df27c62dcfa4fb99bf26213e83263f4bdadab235ddcf3728`。

**本轮重新核对该 SOURCE_MANIFEST 的 19 份源 + 9 份依赖，共 28/28 与 325d 字节一致。** 另三次观察算子早期 5 passed / 396 skipped 的资格记录中 9/9 固定源/文档仍匹配；不将这 5 项额外加成独立当前完整测试数。上游声明 test/fix 后源码不变；本轮没有重跑。没有新 Bazel build/test，只有其 fixture/runfile 声明及格式检查。

来源：[stopping-pair README/资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/hcsn_stopping_pair_consumption_20261231/README.md)、[SOURCE_MANIFEST](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/hcsn_stopping_pair_consumption_20261231/SOURCE_MANIFEST.json)。

### 2.3 尚未被这一增量关闭的采用链

“artifact kind 是 Parameters”和“实际参数消费成功”不等于 learning producer 产生了新参数、签名提案被接受、Cell 当前定义升级、独立选择和下一任务采用。

两条新 CLI 都是只读数值请求；其 ledger/witness 不变正是通过条件。并未构造普通轨迹→独立 outcome/evaluation→完整 Dataset-backed 提案→同 live writer 的成功新参数提交→CURRENT/Cell adoption→下一任务使用。这些请求不提供新的任务/episode、成本观测、奖励来源或正式生产 signer。上游 README 同样把 DatasetIndependent authored-publication producer 及普通授权 caller 列为后续。

本轮 399 文件差量中，`hepta-agentd/src/plasticity_*` 18 项及 `shared_terminal_parameter_plasticity.rs` **与 79313 完全相同**；`hepta-codex-adapter/` 17 entries 和 `native_app_server.rs` 同样无改动。因此不能仅凭新 lattice/pair consumer 宣称已有参数 producer 或普通 MCP capture 的缺口被关闭。此前 PR8914 的 NoAdmissibleUpdate 历史 fixture 仍不是 successful changed-parameter adoption。

## 3. HIA 与记忆：已存在有限 native 执行，不能概称 interpreter-only

| 上游新增/澄清对象 | 已保存账目 | 能支持的范围 |
|---|---|---|
| Clock memory MCV1/MIV1/MSV1 | 153 owned native：91 正常、62 拒绝；86 条真实状态延续边；另 6 build native，总159；额外6非native Core VM | 五组固定序列及拒例的完整缓冲一致、有限 S<=33/C<=8 ABI；不证明观察真实性、持久 Cell owner、任务充分性或效用 |
| Lattice stopping native | 103 owned +12 build native=115；额外12 Core VM；主59正常/43拒绝，冷1正常 | 九态算子固定输入、冷进程相同数值契约；不证明持久 belief frontier 恢复或外部动作 |
| Integer mass Bellman 原526 | 520 owned+6 build native；补明另有6 Core VM | 原K=1/h<=3/两终止动作固定运行；当前 host raw.py 修订不得借用旧526 runtime 身份 |

Clock 和 lattice 上游均另保存只读完整原归档审阅，核到输入输出字节、服务/lease/回执及 owner 结束；这些原件审阅是上游工作的证据，本轮只读其公开结果/账目与审阅说明，没有伪称亲自重验全部私有 service DB。哈希及可写 JSON 也不能单独证明不可信宿主执行。

新 Clock capacity field 实际是在给定插值、价值敏感度和成本假设下最小化 `alpha/sqrt(m)+beta*m+zeta`，直接构造稀疏 F/G。v2 修复公开 dataclass 构造/replace 绕过对象一致性的接口：复用4803原目标包围、12选择条件和4份原基因，27拒绝、4+4构造/replace往返、位宽与规范化检查通过；**0新 native/model ingest/自然观察**。新时钟需要真实完整窗口或原记录严格重放，不能凭摘要补历史。

原 Integer raw parser 与 Clock restore 新校验已采用且有独立19项有限控制：cap+1 在 SHA/JSON 前拒绝、reason/action/depth 结构一致性；原526只对应修改前 raw 身份。该19项是输入校验，不是新 HIA 部署资格。

来源：`research/clock_memory_native_qualification_20261231`、`clock_memory_native_independent_review_20261231`、`lattice_stopping_native_qualification_20261231`、`lattice_stopping_native_independent_review_20261231`、`hcsn_clock_memory_capacity_20261231` 及 `tools/hcsn/integer_mass_bellman_native_20261231/INPUT_GUARD_ADOPTION_20261231_ZH.md` 的固定 325d 原文均收入 upstream。

## 4. 数学/科学和运行恢复必须分开

- **R15 常漂移指数时钟已执行**：上游唯一 Colab CPU 请求18个 F64/F32字段和8个负控通过；科学0.283802644秒。F64最大率/Fano/C上界约4.11e-17/2.25e-17/7.90e-18，F32约1.91e-8/7.67e-9/2.96e-9，原1e-9/1e-7门。它是固定常漂移控制模型；financial_v1 的 SOURCE/EXECUTION_STATE 仍为0 science、0 fields、未部署，不能用前者填后者。
- **R10 已保存后处理收紧**：6/6 coarse 通道、768/768时间格通过原绝对误差0.02门，消费原R9保存值，没有新jet/ODE/轨迹。原R9失败和成本保留。另有明确辅助进程范围补充：历史 platform.platform() 可能启动 uname，实际次数/单独费用未观测；不能把单科学Python调用扩大成整个包装零辅助进程。
- **R16、R17 仍未科学资格**：R16完成数值/包装源码与静态准备，platform元数据路径已修但0数值执行；R17当前是联合变换等推导，numerical_executions=0，runtime_adopted=false。
- **NDU 两组新接口/数学审阅**：TV104/P256 与两矩/分段时间一致边界文件接受范围仍为数学或接口条件，未产生实现、自然校准或新 native 资格。本轮只读各 README 的状态，不宣称重新证明其全部推导。
- **R14 最新提交并未恢复运行**：`absence_retirement_candidate/STATUS.json` 明确源已准备，但 imports/AST/execute均0、未部署、无provider mutations；原科学次数为 null、状态 unknown。新退役终态要求真实当前缺席、双持久future fence等，当前只是候选合同；不能把“新候选零执行”写成“旧unknown零科学”。post-freeze只读refresh的H成功仅代表查询返回，仍无cloud receipt/artifacts。
- **R11 input observer 仍未通过**：第二次原 Cargo check 同时留下3个真实缺失include JSON及分配失败；新静态核查922件快照/561份Rust/287候选，找13个缺失literal目标，10个属于依赖自身tests/bench不在该root所选命令。补3件会成为925，但尚未新物化/编译、36测试未执行、内存问题独立未解。旧UNKNOWN不变。

以上原文固定在325d，不随之后main变化改写；完整文件名和内容由 SOURCE_REVIEW_SCOPE / SOURCE_VERIFICATION 定位。

## 5. CI 与后续工程判断

`.github/` 全181 entries、root `scripts/` 全201 entries 相对79313均无对象变化，原 Cargo manifests/lock 本差量也没有新增修改。三个相关 crate 的 BUILD.bazel 有 fixture/runfile 变化；本轮没有新远端CI结果，也没有资格把 scoped 80项当全仓通过。

当前最有价值的后续不是再复制一套 trainer/owner，而是沿既有 typed live producer 查明一个合法同 profile 的正向参数提交 fixture：完整原 Decision/ACK 与独立 outcome/evaluation、原 Cell frame/source owner、nonce/intent/资源/model/cost绑定、明确参数变化、签名提交及持久读回，再单独证明授权采用/下一次消费。只有达到对应阶段才能关闭该阶段；这些新只读模型consumer可以作为后继消费接口参考，不能替代前置授权或训练来源。

## 6. 交付与复现身份

目录重算 job `1a2cdf291c1-13a23-5bbb` succeeded/0、完整持久输出；79源核对 job `1a2cdf49001-13a23-5bd8` succeeded/0。两者只是文件/对象检查，未运行模型。

库存原件、完整差量、6569树校验、45原查询响应及670复用映射、79份原文和资格比对均保留。发布会给这些文件各自的 SHA256/Git blob，主研究分支由根代理正常 CAS 提交；本轮不改 main，不重复上游已完成实验。
