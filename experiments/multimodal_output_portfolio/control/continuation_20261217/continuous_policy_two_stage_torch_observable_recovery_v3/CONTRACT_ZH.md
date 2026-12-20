# Observable recovery v3：完整准备合同

## 状态

本包仅完成静态字节装配，作者没有执行 H、staging、科学程序、项目 import、AST、compile 或 Git ref 写入。ROOT 是唯一实际 launcher 与 ref writer。原 v2 冻结包 37 件 payload 已全文逐字核验，原目录未覆盖。

科学源 validate_index3.py 与 v2 完全相同：50621 B，SHA256 9d1f838d73aef6b8fe6626ac2b343c0b90dc0da8b0a8cab197cc39c596fbd51d，Git 249b50503347323d5dc9c4c194ac735fbe55c694。SOURCE.diff 为空。22 个阶段标记、32 条上限、每条 1024 B、总 16 KiB 日志、28 个原科学函数及所有数值菜单不变。准备完成不是科学运行通过。

## 原 v2 的 unknown 与正式 fence

原 staging job 为 1a2935c966e-774e-c40f，request digest 为 b71ec9021fc1808fe4f56baaa5b5a641e08d556e30ad0c4e9c29b8568c29043c，key 为 ndu-two-stage-index3-torch-observable-stage-v2。启动返回 launch_unknown；后续 status/read/binary-read 及原 native 响应没有证明正常终态。完整原件保存在 history/observable_v2.ROOT_STAGE_OBSERVATIONS.json 和对应 ROOT_STAGE_NATIVE_* 文件。

正式 reconcile 与 retirement 原件已保存在 history/observable_v2.ROOT_STAGE_RECONCILE_AND_FENCE.json：15190 B，SHA256 0bc31a665b891db1cd9a4c62740437afd1af973543ddb1912a93d2eae610ba8b，Git 4e262bdee870c65ef2bf46e554507b8702e24ac9。作者完整读回本地文件并从 immutable Git 正常取回全文，确认原字节相等。RECOVERY_FENCE_BINDING.json 绑定原响应及解释。

正式响应为 retired_unobserved，future_original_launch_fenced=true、retirement_publication_confirmed=true；fence 820 B，SHA256 917133b5bd312e676fad92247531044e8f57251a744511f7757133eb2368715b。historical_execution_outcome 仍是 unknown，current_process_quiescence_verified 仍是 false，business_effects_reverted=false，original_request_must_not_be_replayed=true。

因此不能说原 staging 从未执行、没有旧进程或旧进程当前已静止。fence 约束原请求的后续启动，原执行历史继续不确定。作者最初收到 ROOT 消息时写出的 history/ROOT_RETIREMENT_REPORT.json 也保留；其中“当时尚未持有原响应”反映形成顺序，不覆盖后来收到的原件。PROCESS 的 parent_report 是该早期来源，最终原响应由 RECOVERY_FENCE_BINDING 单独绑定。

ROOT 明确要求新建隔离 v3 数据 staging。原 stage.py 只有固定字节读取、校验、复制和报告；新 stage 保持相同行为，不含科学调用。原请求不重放，原 namespace 不复用，失败不替换。v1 c1b8 科学失败以及 import-only 原证据也逐字保留；import-only 成功不能替代科学验证。

## v3 执行身份

| 字段 | 固定值 |
| --- | --- |
| task_root | /home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v3 |
| unit | hepta-two-stage-index3-torch-observable-v3.service |
| staging key | ndu-two-stage-index3-torch-observable-stage-v3 |
| science key | ndu-two-stage-index3-torch-observable-science-v3 |

现有 desktop Python 复制文件仍为 /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python，8014048 B，SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a；Python 3.12.3、Torch 2.14.1+cpu 不变。没有安装、下载或后端切换。

checkpoint 仍从 /home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1/run_01/checkpoints/incumbent.f32le 复制，3308492 B，SHA256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。本地准备没有创建或下载 checkpoint；未来 stage 必须核验原路径与完整 postimage。路径日期字符串只是已固定的执行身份，不作当前日期主张。

## 完整执行差异

| 对象 | v2 → v3 允许变化 |
| --- | --- |
| validate_index3.py | 0 字节变化，同一 Git blob |
| launch.py | TASK 的 v2→v3 与 UNIT 的 v2→v3，各一次；反向替换精确恢复 v2 |
| stage.py | TASK 的 v2→v3 一次；反向替换精确恢复 v2 |
| INPUT.json | 仅 16 个 inputs/*/path 目标前缀，source、candidate_origin、runtime_profile、各 bytes/SHA 不变 |
| RUN.json | task_root、unit、launcher SHA/Git、science_input SHA/Git，共六个叶子；文件字节数相同 |
| expanded staging | task_root、science_input SHA/Git；21 payload 中 INPUT、RUN、launch 内容与 pins 更新 |
| wire | 同 canonical JSON、zlib level 9、base64 规则重建；compressed/expanded pins 同步 |
| STAGE_PROCESS.json | args[5] stage 源、args[7] stage SHA、args[9] wire SHA、完整 stdin 和 v3 key |
| SCIENCE_PROCESS.json | launcher 路径与 SHA、RUN SHA、完整 stdin、cwd 和 v3 key |
| BUDGET.json | 元数据 schema、launcher SHA、wire 实际字节数；资源上限与数值菜单不改 |

21 payload 相对 v2 有 18 件逐字不变，包括科学脚本与最初的 17 件输入/来源文件。相对最初 v1，仍是同一组 17 件原 payload 保持不变。TRANSPORT_ORIGINS.json 对两个口径分别记录。

EXACT_EXECUTION_DELTA.json 提供完整 JSON 叶子变化和全部 payload 的新旧 pins。对超过 1 MiB 的 wire 用完整 byte pins 标识；原字节分别在两个冻结 STAGE_PROCESS 中，v3 请求完整内嵌 21 件 payload，checkpoint 则从上述固定 desktop 原路径复制，没有占位符。SOURCE、LAUNCH、STAGE、INPUT、RUN、SCIENCE_PROCESS 的统一 diff 已保存。合同、历史、索引、ready-call 的变化是新身份与证据的配套元数据，不改变实际科学算子。

## 科学问题与原预算

候选保持既定 index 3，460 B POLICY_CANDIDATE.f32le 的 SHA256 为 88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990；CANDIDATE.json 的 SHA256 为 4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c。完整 checkpoint 的 827008 个非 policy f32 词保持原逐字门。

仍须原 baseline 的 72 节点全部实际 p 词/counts 一致后，才运行候选 72 节点。continuous、fine64、Hamilton16 的既定 laws、三组 NDU profiles、32 κ 诊断及 saved-node 菜单保持原样。没有 encoder/head/advance/codec 新调用、完整树重建、训练、反向传播、随机初始化、抽样、参数更新或候选重选。

| 层 | 保留上限 |
| --- | --- |
| 科学工作 / 发布 CPU | 26 / 29 秒 |
| 科学工作 / 发布 wall | 75 / 80 秒 |
| 科学 alarm / RLIMIT_CPU | 85 秒 / 30、31 秒 |
| 科学 systemd | 90 秒，1 GiB memory，swap 0，CPU 100%，CPU affinity 0，nice 15 |
| 科学 carrier | AS 128 MiB，CPU 20/21 秒，alarm 115 秒，H timeout 120 秒 |
| staging | AS 128 MiB，CPU 20/21 秒，工作 CPU 18 秒 / wall 90 秒，alarm 100 秒，H timeout 110 秒 |
| transport | wire ≤ 1048576 B，expanded ≤ 2097152 B |

v3 wire 1045646 B，原 cap 余量 2930 B；完整 STAGE_PROCESS 1057209 B。expanded 和请求所有 pins 在 TRANSPORT_ORIGINS、PROCESS、DELIVERY 中。stdout/stderr、产物、FD、FSIZE、CORE、systemd 属性的其余限制继承原件并核对。HOME、home、CODEX_HOME 不覆盖。carrier 与科学 unit 是不同组，不把合计内存称为 1 GiB。

## ROOT 一次调用及结果门

1. 审阅完整源、精确 diff、INPUT、RUN、PROCESS、BUDGET、两个请求及原 unknown/fence 证据。
2. ROOT_STAGE_CALL.js 从固定 Git blob 读取完整 STAGE_PROCESS，仅发起隔离 v3 数据 staging 一次；本作者没有执行此 JS。
3. 必须取得 v3 staging 原正常终态、exit 0、完整 STAGING/environment、报告前 25 件文件与 checkpoint 完整 postimage。失败或未知时保留前缀，不能据此启动 science。
4. ROOT_SCIENCE_CALL.js 在前述门完成后读取固定 science request，再发起一次；不自行 stage。原 T operation 1a293377fff-774e-c30e 正常 exit 0/stopped 由 ROOT 先前报告，作者没有额外 H 观测。
5. 科学完成要求正常 exit 0、同一实际观测 unit/cgroup 已停止、七件原产物齐全、完整 manifest、输入 postimages 和独立核对。
6. 没有自动 retry、旧 key 重放、旧目录复用、限额提升或自动采纳。准备、日志标记和 import-only 不证明科学问题已解决。

## 静态验证与交付

prepare_metadata.py 仅使用标准库处理字节/JSON/diff，全文先读后执行。正常终态 ca2cdb、exit 0，401 项检查通过；57 个装配文件写入并全文字节读回，v2 的 37 件冻结 payload 及 DELIVERY postimages 保持原字节。新收到的正式 fence 为后续只读证据绑定，不修改这些执行 payload。

该次 metadata 执行没有加载项目或科学模块，没有 AST、compile、H 或 ref 写入。不可变 Git 创建、全文取回比较及所有交付 pins 记录于 DELIVERY.json。实际 Torch 运算、数值结论和科学完成状态仍等待 ROOT 真正运行。
