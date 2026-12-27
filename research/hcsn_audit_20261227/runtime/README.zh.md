# HCSN：Runtime、HIA 与 Colab 实证审计

日期：2026-12-27。完整路径清单基线：`c56c787266bb3f56fc28bab0330014bd4688e9c8`。本轮三组冻结数学/编辑源码由 `c7763af26d06af9fa6d07eff4c0cb4f5a37b9384` 包含。

## 已完成的结果

本轮通过现有 HeptaRuntime 在 Colab CPU 上实际运行了三组新资格：监督目标生成 12 项检查、顺序编辑 9 个测试、收缩与有限差分资格全部通过；31 项模块/子回执源码身份检查全部通过。完整 JSON、ZIP、stdout、stderr 已取回，每个传输块、整文件、ZIP CRC、内部 manifest、源码 payload 和成员 SHA256 均已核验。结果在 `cloud_v2/colab/`。

同一请求最终为 `COLLECTED`，预期产物缺失数为零；本次创建的 Colab runtime 已由 collect 释放，`release.phase=released`，`release_submit_attempts=1`。没有接管他人的 runtime。

当前 HIA 有真实整数原生后端和 Q30 边界子算子，没有已发布的 FP64/exp/log/CDF/矩阵数值 ABI。Q30 原生执行不能写成整个 HCSN 已由 HIA 原生训练。历史 Q30 公开包有五份脱敏回执与原 manifest 字节哈希不同；build、capture metadata 与 task cost 三份已完成原始/公开版本全字段核对，分别只相差六个、一个、一个已观察路径字符串。

## 1. 范围与集成

原完整 `git ls-tree -r --name-only HEAD` 包含 21,103 个路径，其中 `codex-rs/` 10,423、`research/` 7,720、`tools/` 1,193、`tools/hcsn/` 1,059。`REPOSITORY_SCOPE.json` 说明范围：全路径 census 不等于全文件逐行语义或安全审计，本分工精读 HCSN 数值、任务、产物消费、注册和 Q30 证据。

| 模块 | 实际实现及边界 |
|---|---|
| `hepta-neuron/src/hcsn_pen_phase.rs` | Rust f32；24 cell、8 步二维 PenDigits、10 类；表插值、解析首达时间和 hard reset；须与新连续边界训练模型分别评价 |
| `hepta-neuron/src/hcsn_qvi.rs` | 166 参数、8 cell、40 active/8 age；Rust f64、Euler/FIFO、研究用途；不是任意步长连续 PDE 精确解 |
| `hepta-neuron/src/hcsn_shadow_readout.rs` | 固定七维特征 streaming ridge head 消费与来源检查；不负责生成特征或证明整网编辑 |
| `hepta-agentd/src/hcsn_pen_model.rs` | HCSNPD01 产物/registry 身份检查与预测；载入不证明训练质量或采用授权 |
| `hepta-automation/src/hcsn_job.rs`、`hcsn_taskflow.rs` | start/status/cancel、任务身份和证据检查 |
| `hepta-learning-artifacts/src/hcsn_candidate.rs` | `prepare_hcsn_publication_v1` 只接收 TaskLossBackpropagation，检查完整梯度/cell/步数；局部解析编辑不能冒用 BP 回执 |

上述路径均位于 `codex-rs/`。crate 和模块已注册；未重跑整个 Rust workspace。QVI 与 HCSNPD01 的格式和激活语义不能混用。

## 2. 当前 HIA 合格范围

本轮实际读取 manifest 及其精确 artifact，保留在三个 `hia-*-observation.json` 文件。

| 项目 | 观察 |
|---|---|
| Catalog SHA256 | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` |
| Backend profile | `hia-backend-v1`，SHA256 `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee` |
| Direct profile | `hepta.hia.program.direct-linux-x86_64.v1` |
| 目标/ABI | x86_64-unknown-linux-gnu；integer/bool 标量输入，至多一个 scalar/unit 返回 |
| 链接/证明 | GNU ld；无外部 assembler/LLVM fallback；self_hosted=false，universal_backend_refinement_proved=false |

支持整数 checked/wrapping 算术、比较、布尔、分支、命名调用、byte buffer/owner/loan 等操作。当前 opcode 表没有浮点、exp、log、CDF 或专用矩阵数值操作。这限定当前安装，不排除建立经误差验证的整数近似。两个显式 schema/profile describe 请求曾返回 HIA_OBSERVATION_UNAVAILABLE；随后通过成功 manifest 的精确 URI 读到了保留合同，没有将失败观察当成成功。

HIA 可优先承接有误差预算的热点算子、边界松弛和受约束推进。完整浮点 HCSN 原生化仍需稳定特殊函数/近似、批量 ABI、JVP/VJP、跨平台 ABI 和端到端性能证据；编译器不会自动提供目标、时间信用分配或泛化保证。

## 3. Q30 公开证据

历史核对 `S=2^30`、`B,T,A∈[0,S]` 实现：

    Out = floor(((S-A)*B + A*T + S/2)/S).

范围检查先于算术，中间量不超过 `2^60+2^29<2^63`，输出保持盒内。原报告含 402 个 frozen cases 和 28,672 个以实际 native 输出作下一状态的调用；整数 oracle 不一致、越界和逐步 binary64 包络违反数均为零。本轮核查保留字节，没有重放旧 native 实验。

指数系数由外部预计算后量化；内核不计算 exp，不实现完整 Call/Put/首达概率，也不是处处 C1 训练映射。独立 supplied-ELF refinement 为 unsupported，原因是 `int.mul.checked` 超出该 validator 的 Safe Core。有限测试、整数界、Core 准入和全输入机器 refinement 是不同事实。

`Q30_RETAINED_BYTE_REVIEW.json` 和 `Q30_PUBLIC_PACKAGE_INDEX.json` 对照原 manifest。五份差异回执是 FORMAT_RECEIPT、BUILD_RECEIPT、CAPTURE_METADATA、COST_LEDGER_TASK、SUPPLEMENTAL_EXECUTION。

`Q30_BUILD_PUBLIC_PROJECTION.json` 给出完整 build 字段核对：原始 8,336 字节，公开 7,942 字节；所有 keys、list lengths 及其余 leaf values 相同，六个精确 JSON pointer 被替换为 `/REDACTED_LOCAL_PATH`。按同样紧凑序列化可精确得到公开字节。

后续 [q30_remaining](q30_remaining/README.zh.md) 从实际保留目录取回 capture metadata 与 task cost 的完整原件，两者 SHA256 均精确匹配旧 manifest；分别只有一个路径字符串改变，其余 47 与 56 个叶值相同。比较器保留精确 JSON 数值 token，原 token 位置替换后与公开字节完全相同；七项功能检查含大整数差异、重复键和非法空白拒绝。底层完整成本 artifact 另读完九页、588,827 字节并命中原 SHA256，未将它当作包装回执。原私有路径和 payload 没有发布。

FORMAT_RECEIPT 与 SUPPLEMENTAL_EXECUTION 的完整原件仍未取回；限定目录和文件名搜索零命中，历史进程清单接口另报实际分页源界限错误。已有成功日志不能替代整个原件的字节身份。两项保持未闭合，原清单未改写。

原 `qualify_native.py` 会拒绝仅有公开脱敏 build 回执的原绑定，这是正确的身份行为。原 manifest/binding 未被改写；重现需取得原回执，或建立新的独立资格与绑定。

## 4. Colab 实际执行

`COMPUTE_CPU_READINESS.json` 保存 2026-12-27 08:24:51 UTC 的只读探测：Kaggle 三账户均 HTTP_ERROR；Colab qiqian 为 ACCOUNT_OR_REQUEST_BUSY，sunfo 为 BOOTSTRAP_OPERATION_FAILED；tomas authenticated/profile binding ready/eligible，active runtime=0，ready=true。后续 plan 又检查同一账户，仍 ready 且无现有 runtime。

| 项目 | 已核验结果 |
|---|---|
| 请求 | `hcsn-audit-20261227-qual-v2-882a59df` |
| Profile/实际规格 | public-ml-600s-work1g-art32m-v1；CPU，提供方 accelerator=NONE；600 秒是上限 |
| 单源源码 | 89,881 字节；SHA256 `c52d835c920ee914123d9a7dc4ea9204045a0365e86beff045bcbc9c0e59b93e` |
| 成员 | 14 个 Python 文件及收缩证明 THEORY.md，共 15 个 |
| Python / NumPy / SciPy / mpmath | 3.13.18 / 2.4.6 / 1.16.3 / 1.3.0 |
| 资格计算自计时 | 4.447492995 秒，不含全部配置/收集 |
| 报告 | qualification.json；124,720 字节；SHA256 `ca887c83f613b5686c55b0114b7f4ff4b20069553a11e0caa837b8762576556e` |
| 归档 | qualification_artifacts.zip；87,435 字节；SHA256 `3d6f5073bbdbc4c0ef15144f3eff6b162678587ca8b0848c6ec03c714377daf1` |
| 最终状态 | COLLECTED；compute_succeeded=true；cloud_execution_stopped=true；预期产物无缺失 |
| 资源归还 | released；runtime/kernel/science/release 均只提交一次 |

`cloud_v2/LIFECYCLE_PUBLIC.json` 保留事件时间、原身份与公开投影。计划完成于 08:40:26 UTC，资源归还于 08:47:25 UTC；这段墙钟时间包含配置、观察等待与收集，不等于数值计算或训练速度基准。网络为 provider_default；任务没有申请额外网络、数据集或预训练模型。

资格检查包括 NaN/正负无穷区间端点的明确拒绝。三组 synthetic 检查不是全模态预训练、真实任务精度或训练时间优势证明。CPU NumPy/SciPy 路径也没有被冒认为 HIA 原生计算。

## 5. 版本与恢复

首次 v1 本地整包通过，单源 SHA256 `be72280931a75318329ade8e2ace4c997a0adb126f05d4a968f6c2b6c4d4a4e5`。独立审阅要求拒绝非有限区间端点后重新冻结 v2，仅提交 v2 到云端，旧 v1 结果没有被覆盖。

过程中临时 checkout 所在存储丢失。ROG 的完整 Colab 源码/输出保留；本地持久 cloud_smoke_v1/v2 目录也保留原始 JSON、ZIP 与成员源码。恢复时验证传输块、整文件及归档，两版重构单源均精确命中原 SHA256。`cloud_v1/local_smoke/` 和 `cloud_v2/local_smoke/` 是原数值产物；manifest 从已验证 payload/报告重新生成，不宣称丢失的本地 manifest 序列化字节从未丢失。没有为恢复而重跑云科学任务。

公开生命周期仅替换私有路径和 runtime endpoint；原 digest 仍标识原始对象，不标识脱敏文件。详见 `cloud_v2/colab/VERIFICATION.json` 和 `RECOVERY.json`。首次准备性目录请求因 executable 未用绝对路径而被派发前拒绝；错误记录也保留，没有因此创建云科学任务或重发不明任务。
