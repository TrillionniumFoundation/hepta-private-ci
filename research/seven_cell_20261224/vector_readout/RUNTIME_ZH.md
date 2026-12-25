# HeptaRuntime / HIA 执行与部署核验

日期：2026-12-25。这里记录本轮真实执行的有限测试和部署诊断。方法与数据结论分别见 [PROTOCOL.md](PROTOCOL.md) 和 [DATA_RESULTS_ZH.md](DATA_RESULTS_ZH.md)。

## 1. 实际执行路径

本轮使用 HeptaRuntime 管理的独立 Colab CPU runtime 和专属 kernel，绑定时确认两者均由本任务创建并拥有。没有使用其他任务的 kernel，没有使用 GPU。三个 Kaggle 账户的配额查询返回 HTTP_ERROR；没有把“已配置”视为已计算，也没有在 Kaggle 启动作业。

HIA 编译固定在 Hepta commit 62649f3b05e84ef1309837de52958ca6df8fb923。云端实际编译 readout.hepta，通过相同 adapter.py 和 test_adapter.py 调用生成的 x86_64 原生动态库。Python 负责数据整理、边界检查、FFI、参考计算和实验拟合；Q24 读出的乘加、饱和和舍入由 HIA 生成的机器码执行。

编译器运行所需的 56 个 Python/ABI 文件逐个与该 commit 的官方 Git blob 对照。上传压缩包 SHA256 为 1a73d59b27e0b9b95a635d468f4e93759eca71d9616938a83abfb6386c4e7f68。云端环境为 Python 3.13.18、x86_64；数据实验使用 NumPy 2.4.6。

逐文件 Git blob 对照记录见 [runtime_compiler_subset.json](results/runtime_compiler_subset.json)。

构建使用 foreign_buffer_exports=(("readout", 1 << 20),)。每个 readbuf/mutbuf 在外部 ABI 中展开为指针和字节长度；返回字的高 32 位为 ABI 状态、低 32 位为 Core 返回值。只有有限的缓冲区、形状和数值域得到本轮验证。构建声明没有证明 backend refinement、whole-language soundness 或 self-hosting；11 项测试通过不改变这些声明。

## 2. 云作业和结果

时长来自云端进程 started_at / finished_at，是进程墙钟窗口，不是计费时间、runtime 分配时长或 CPU core-seconds。身份、提交次数、时限及终态见 [runtime_compute.json](results/runtime_compute.json)。

| 作业 | 进程墙钟 | 时限 | 科研程序 | Runtime 终态 |
| --- | ---: | ---: | --- | --- |
| readout 编译、原版 11 项测试、两组调用基准 | 2.539 秒 | 120 秒 | exit 0，11/11 通过 | succeeded，计算停止 |
| Tetouan 首次冻结实验 | 4.347 秒 | 180 秒 | exit 0，final marker 和结果存在 | failed：artifact_contract_failed，计算停止 |
| SITE 已曝光开发集重放 | 1.933 秒 | 180 秒 | exit 0 | succeeded，计算停止 |
| Tetouan 三分区端点元数据补充 | 1.923 秒 | 60 秒 | exit 0，仅元数据 | succeeded，计算停止 |

四个窗口合计 10.743 秒。这些证据不代表已完成 20 小时连续优化，也不把工具通信、分析或空闲 runtime 时间计作科研计算。

Tetouan 外层失败源于启动器把仅异常时生成的 driver stderr 声明成必需产物。科研进程成功；fit、frozen、final_scoring_started、predictions、result 等实际生成的产物均成功取回并核验哈希。保留失败 receipt，没有为了改写终态重跑 final 评分。SITE 启动器预先创建空 driver stderr，完成了产物合同。

初次 buffer smoke 曾暴露安装布局错误：没有源码根 pyproject.toml 时，资源定位使用 hepta/_data/docs。将同一 pin 的 ABI 资源放入正确安装位置后，第二次 smoke 通过；没有伪造源码标记或改变编译器。readout 核验中两个单独 Python 源文件的下载返回 artifact_content_mismatch，未被当作成功。后续数据作业的源码压缩包和 manifest 均通过哈希核验。原始异常保留。

## 3. 性能与方法边界

readout 云基准包含打包、分配、检查、FFI、原生计算和解码，排除编译及进程启动：128×24×6 的 30 次调用平均 3.529 ms；1024×64×16 的 5 次调用平均 95.382 ms。它们不是纯内核耗时。

Tetouan 的同信息比较中，128 行、24 特征、6 输出的批量 HIA 中位数为 1.994 ms，逐输出调用同一 HIA 为 29.686 ms，NumPy 为 0.0171 ms。批量比逐输出快约 14.89 倍，仍比 NumPy 慢约 116.86 倍。逐输出路径没有每次新建 Python 进程，不能把这个比值扩大成对旧框架总开销的直接测量。native 等价核对额外各执行过一次，随后各显式预热一次；NumPy 仅显式预热一次，计时各取 5 次。

SITE 选中 mean_trend 后，128×12×1 的批量中位数为 0.613 ms，逐行原生为 3.861 ms，NumPy 为 0.0106 ms。完整指标见数据报告。Tetouan 未胜过 persistence；SITE 是已曝光开发集的结构能力证据，均不能声称实现 RSI。

## 4. 历史失败与当前部署

初次 manifest 返回 HIA_OBSERVATION_UNAVAILABLE。追踪原始身份后确认，它命中 **2026-11-09 08:11:17 UTC** 的历史作业：当时解释器不存在，exit 127，terminal publication 已确认。同一确定性请求仍返回历史观察故障。因此，“解释器目前缺失”的最初判断需要更正。

当前解释器存在并能运行 Python 3.12.3。控制器由 macOS launchd 管理。实际工作目录是干净的 Hepta commit 2598f4309791d3a023cd5df585ad26810b20c744；解释器来自另一个 retained release 321daf28ef230a532f0f382469a9f6fc4f4fa249。路径分属不同 release 本身不是故障，应以实际模块来源和 pins 判断。脱敏证据见 [runtime_deployment.json](results/runtime_deployment.json)。

当前独立 manifest 读取成功，默认 language catalog 为 v8。**默认 v8 不能推出不支持 v9。** 为检验这一点，本轮显式请求 language_schema="hepta.hia.program.v9"，当前 MCP 返回 E_HIA_OPCODE / “catalog requires an exact primitive schema”。明确的拒绝才是现网与候选版本的差异证据。原始返回见 [默认 manifest](results/runtime_current_default_manifest.json) 和 [显式 v9 请求](results/runtime_current_v9_probe.json)。没有删除或改写历史失败。

## 5. 隔离新版 worker 候选

固定 62649 的源码 sparse checkout 补齐四个官方小工具资产后，完成真实 installation-manifest，以及独立 state root 中绑定 worker/backend/catalog pins 的完整请求与响应。显式 v9 返回 completed，report complete=true，进程 exit 0。

| 身份 | SHA256 |
| --- | --- |
| worker | 1d71d2879b7fb33d7973a5bed9bedeac9a7d8501d2d00aaa4610d1a91d22d4d9 |
| backend | b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98 |
| catalog | e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9 |
| v9 language catalog | 695cf9e33444915c8e83d2d5f8af4c7da367c1c1c6d82a0d9be379a0748407d1 |

这些身份来自实际文件字节。原始记录见 [候选安装身份](results/runtime_candidate_installation.json) 和 [完整 v9 worker 报告](results/runtime_candidate_v9_report.json)。这项 smoke 验证安装身份与语言发现；原生 buffer 编译及执行由 Colab 测试独立覆盖。没有声称生产 MCP 已升级、所有 HIA 工具已端到端验证，或修复了当前解释器缺失。

可回滚升级应使用完整的并存 release：同时绑定解释器、工作目录、安装 manifest 与独立 state root，保留旧 release 和配置备份。先在新实例完成发现、buffer 编译和有时限执行，再考虑切换控制器。不能只改一个路径或 catalog hash。共享服务切换可能影响其他任务，本轮没有执行；固定源码 CLI/library 路径已经支持继续开发。

## 6. 生命周期与未关闭项

上表科研计算均已有 stopped 证据。随后经受控 account launcher 请求释放本任务 owned runtime/kernel，返回 authorization_required / AUTH_KEYRING_LOCKED。

**计算已停止，资源释放未获确认。** 不能把两者混同，或声称消除了后续空闲资源占用。脱敏记录见 [runtime_release.json](results/runtime_release.json)。后续只能在原账户 keyring 正常解锁后，针对同一 owned provision key 经原入口协调释放。本轮没有修改凭据、绕过门禁、直接调用替代传输关资源或停止其他任务。

原始 ZIP、预测数组、原生库、启动脚本和完整回执保存在授权远端任务目录；仓库保存审阅所需的小型证据。Tetouan 端点补充使用原始 ZIP 和 load_archive/windows 函数生成，final indices 与原预测逐项一致，不重拟合、选模型或评分。见 [压缩端点](results/tetouan_indices.json.gz) 和 [核验元数据](results/tetouan_indices_metadata.json)。

仍需分别处理预测质量、FFI/打包开销、生产 MCP 显式 v9 部署资格，以及账户解锁后的资源释放。这些事项不会因有限原生测试通过而自动关闭。

## 7. 有符号 affine 的云复核尝试

新增有符号读出在本地通过 8 项测试后，本轮只尝试原 owned provision 的正常受控提交和执行入口，没有创建新资源。提交建立了本地队列；run 随即返回 AUTH_KEYRING_LOCKED / AuthRequired，宿主进程 exit 2。

原队列核对结果为：向云派发次数 0，dispatched_at=null，cloud_receipt=null。随后使用同一受控 CLI 的 cancel，原队列终态为 cancelled、local_only_cancel=true。cloud_execution_stopped 的原始标志为 false，记录原样保留；它没有被改写成一次运行后停止的云计算。

该次 Colab 尝试没有产生有符号版本的云测试结果，也没有被加入前述已执行作业的耗时统计；后续经已授权 ROG 执行的独立验证另见下一节。取消未派发队列不等于删除 runtime/kernel；账户 keyring 阻塞及资源未确认释放仍然存在。完整脱敏身份、错误和清理结果见 [signed_cloud_attempt.json](results/signed_cloud_attempt.json)。

## 8. ROG 上的有符号镜像独立复核

随后使用原已授权 ROG CPU executor 的任务独立目录，保留独立源码、构建目录和回执，没有改变共享服务，也没有通过此入口操作被 keyring 阻塞的 Colab 资源。项目源码固定在 b20839fd2259d450143957f0b4c3650efe0312b3；编译器使用实际干净 Git checkout，固定在 62649f3b05e84ef1309837de52958ca6df8fb923。构建依赖 build.py 同样取自 b20839，其附加 SHA 已单独记录，没有改写原 14 文件运行 manifest。

同机实际构建的 signed.so 为 23,416 字节，SHA256 为 ad8c13ed365101254600e78a526f69d0e38f0f9dae8903ac0da346c7edad3974。它与此前本地 ELF 的哈希不同；没有把本地镜像身份代填为 ROG 构建身份。构建路由、源文件 SHA 和导出合同见 [ROG 构建回执](results/metro_r3_build_receipt.json)，源码准备步骤见 [准备摘要](results/metro_r3_preparation_summary.json)。

在该镜像上执行同一提交的 test_signed.py，8 项纯 synthetic 数值与 ABI 测试通过，进程 exit 0，外层墙钟 0.170 秒。覆盖整数及有理数 oracle、正负 ties-to-even、无输出裁剪、最大受支持形状、输入拒绝及缓冲区 ABI 等有限合同。该独立测试没有读取 Metro 数据，没有重跑 Metro 实验；四个 Metro 结果 JSON 前后字节一致。见 [8 项测试回执](results/metro_r3_signed_tests.json) 和 [原始 stderr](results/metro_r3_signed_tests.stderr.txt)。这些是原生实现验证，不是预测质量证据。

## 9. Rust 参数准入与持锁接口的实际包门禁

Rust 验证使用独立源码 checkout、Cargo home、target 和任务私有 cargo-nextest 0.9.154，固定已安装 Rust 1.96。源码基准为 f38fe63c81563e378ca9999506b760b3df6ae3af，加上 affine、reader 和薄转发三个补丁；最终七文件 SHA 与交回项目的文件逐个一致。Cargo.lock 未变。完整身份见 [最终源码清单](results/rust_final_source_manifest.json)。

按仓库入口完成 scoped just fix 和 just fmt 后冻结源码，再顺序执行下列 just test 门禁。Clippy 有警告，不能表述为零警告。Clippy 自动触及的两个无关旧文件已在独立 checkout 中保留差异记录并恢复为基准字节，未提交无关修改；所有最终门禁前后七文件 SHA 均稳定。

| 门禁 | 实际结果 | 外层墙钟 |
| --- | --- | ---: |
| codex-hepta-agentd 的 sequence_parameters target | 17/17 通过，0 跳过 | 21.345 秒 |
| codex-hepta-agentd 完整包 | 401/401 执行项通过，12 项按原 local profile 跳过 | 89.997 秒 |
| codex-hepta-infer-worker-host 完整包 | 197/197 通过，0 跳过 | 54.819 秒 |

三项命令均通过 just test 使用仓库 nextest 入口，带 --locked 和 --test-threads 4；完整 argv、退出码及原始 XML 见 [最终门禁索引](results/rust_final_gates.json)。17 项 target 属于完整 agentd 包内的同一批测试，不能重复计作额外独立覆盖。agentd 的原始 JUnit 只收录 401 个执行项，所以 XML 的 skipped 节点数为 0；12 项跳过来自 nextest 的实际汇总，两个计数来源没有混用。

保留两类历史记录。首次完整 agentd 包为 397 通过、3 失败，失败均因实际 CLI 前置产物 CARGO_BIN_EXE_codex 不存在；随后在同一私有 target 中构建 codex-cli，最终完整包的三个对应 driver 用例全部通过，没有加排除规则。更早的 10 项 affine 定向测试已真实通过，但第一次 collector 查错 JUnit 路径写入 tests_run=false；原 receipt 保留，纠正记录引用实际原始 XML，没有篡改字段或重跑原测试以替代证据。历史 10 项、16 项和最初整包失败与最终 17 项、两个整包成功分别归档。

本节关闭的是这七个 Rust 文件在两个指定包中的构建与测试门禁。它不代表整个 workspace 的全量测试通过，也不代表 native loader、完整 worker 执行接线或 RSI 已经完成。

## 10. Metro R3 单次执行与终态

项目 b20839 和 14 文件 manifest 在首次真实数据访问前已发布冻结。ROG 单次执行使用上述本机 signed ELF，Python 3.14.4、NumPy 2.3.5，CPU 上限 1 核、内存上限 4 GiB，BLAS/OMP/MKL 线程均为 1。脚本先解析官方 UCI Download 链接再取档，未传 synthetic fixture 参数。执行外层墙钟 9.687 秒，进程 exit 3；这是保留的 data_eligibility_failed 终态。

冻结要求为 fit 至少 512、selection 至少 256、final 至少 512 个合格端点，以及至少 12 个非空 final ISO 周。实际为 466、426、1866 个端点和 85 周；只有 fit 计数不足，差 46 个。资格检查仅用时间、完整性和冻结窗口规则。fit_started、selection_scored、final_scored 均为 false；没有训练、选模或终评，没有放宽阈值重跑 R3。见 [原 run.json](results/metro_r3_run.json) 和 [原资格结果](results/metro_r3_qualification.json)。

原档包含 48,204 行，规范化后 40,575 行，合并重复行 7,629，发现时间缺口 2,588；没有冲突重复组。原 ZIP、规范数组、端点数组、同机镜像和真实 Git checkout 保留在授权远端任务目录。仓库保存小型原始 JSON、逐文件哈希与明确标为脱敏派生的启动摘要，见 [产物索引](results/metro_r3_artifact_index.json)、[来源访问记录](results/metro_r3_source_access.json)、[规范化记录](results/metro_r3_canonicalization.json) 和 [执行摘要](results/metro_r3_execution_summary.json)。此次资格失败本身不提供预测性能优劣结论。

在 [ROG 终态观察](results/runtime_rog_terminal.json) 记录的时点，本批 Metro、signed 单测、Rust target 和两个包门禁五个作业均已确认终态，未自动重试。这个观察仅适用于列明的本任务作业；它不等于删除基础设施，也不改变先前 Colab 资源释放未获确认的状态。
