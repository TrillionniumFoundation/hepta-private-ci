# Agentd R5 三路径与剩余门：独立源码终审

## 结论与范围

**ADMIT_CONDITIONAL_SOURCE_ONLY。在本报告所核的冻结源码、真实 R4 来源和声明的执行边界内，未发现必须修改的确定阻断。**

此结论允许 root 接续审核和执行所给 R5 normal；它不是 Cargo 构建、Rust 编译、nextest 或 Agentd 生命周期的实际通过证明。同行没有导入候选，没有调用其读取器、安装器或监督器，也没有执行 H、Cargo、测试、模型或 Git ref 操作。

本次全文语义范围是：三个新文件、完整 635 行控制器（嵌入 ZIP 字面量另行逐字解码核对）、完整协议及差分、原 `run_command`。原 `run_build` 只审实际复用的 `GATES`、路径/源身份函数和导入入口；其他未被 R5 调用的旧主程序不扩为本次新批准。10,480 项是完整**来源描述符与执行时逐文件身份门**，不是声称人工逐行审过 10,480 份代码。

## 冻结身份

| 对象 | 字节 | SHA256 |
|---|---:|---|
| R5 SOURCE_MANIFEST.json | 4,904 | `e2b7e34aa0407c3944857c270b23f80d3ee30aa29d91a4c88cd6edd2ed454d5b` |
| R5 SOURCE_ORIGINALS.zip | 340,665 | `92c390a9524dcdc898c48036efa0469d43a54f63206e3c7ab4f9ea3ff0e2d240` |
| APPLY_RESUME_R5.py | 490,294 | `6fd95322379c33c6e908def6d9f4761110cd156e06263b747b435e5e8b0dd2af` |
| NORMAL_REQUEST.json | 491,301 | `c5aae5b037f3e25f9e27665d695cd26c042a35b3f91c9765b8d39db205572e68` |
| R4 实际 RESULT | 32,622 | `805b9dbeb140aa25e5cda61725b9875d19e86a6a85675b984e97a5f2a3f22b15` |
| R4 实际完整源闭包 | 2,948,627 | `3578981be64e3399a0a26928ee9c04e37ed42384224062a4ac89d74c089067b3` |
| 原研究源闭包 | 2,236,015 | `e62c00d2f3c3007281c7a84ef0baa6bc9f3840ee4ff3e814f9b253d908062099` |
| R4 完整 Agentd stderr | 960,606 | `8b924d6cdd131baf4db015d0a75ce97cb32b91f360190bcaa5244ca6362a9265` |
| R4 完整 owner stderr | 941,821 | `079544042993c02463ad09b143ce8367513d4f05babf741adc9bd8c03f56dcea` |

源目录是 `/workspace/library-files/hepta_private_ci_29c21622_work/runtime_hia/agentd_lifecycle_r5_v1`，控制交付在同名 `_delivery`。本同行的 `originals/` 保留完整候选 ZIP、真实控制脚本、完整 normal、HANDOFF、MF 和可读投影；不把只保有描述符的远端文件说成本地完整原件。

## 1. 精确三路径修改

独立用前后原字重新生成统一差分，与冻结 `R5.patch` 完全相同。没有新增或删除运行源码路径。

| 路径 | 实质修改 | 未改变的边界 |
|---|---|---|
| `codex-rs/hepta-agentd/src/objective_input_tests.rs` | 容量场景保留原入口；原 Generation、Agent、Bytes 三个循环场景各成为独立测试，主体搬入共同 helper | 原 signed-control/伪造输入测试、容量拒绝计数、Agent/generation 检查、所有断言、cancel 与 task await |
| `codex-rs/hepta-agentd/src/objective_input_replay_tests.rs` | 原 Grant 入口保留，Memory 增独立入口，共用原撤回场景主体 | 原 owner-produced 记录、grant/purpose/workspace/receiver 限制、DENY_ALL、持久重开、撤回后拒绝和先前导出不变 |
| `codex-rs/.config/nextest.toml` | 仅增一个 max-threads=1 的测试组，以及匹配三个确切 fleet 名称的 test-group override | 原 timeout/retries、选择整个 Agentd package 的命令及所有其他 TOML 值 |

元数据检查不是只比较断言数量：两个原循环的**完整主体**，分别去除每非空行四个前导空格后，与新 helper 完整主体逐字相等。原 capture 容量主体和之前的 signed-control 测试原字保持；原 replay 前缀和后续 large-objective 测试保持。五个 enum variant 各由一个入口调用一次。两个文件合计保留四个旧测试名，恰新增四个名，未加 ignore 或移除旧测试。

独立 TOML 解析后，移除新增组和新增 override，整个对象等于旧 TOML；新增 override 只有 `filter` 和 `test-group` 两字段。三个目标名称都存在于原 research source 的对应文件，源 SHA 与研究闭包相符。

nextest 官方说明：测试组的 max-threads=1 对成员提供跨测试调度互斥；进程内静态互斥不能统筹 process-per-test worker。`=字符串` 是精确匹配语法。参考官方 [test groups](https://nexte.st/docs/configuration/test-groups/)、[filterset reference](https://nexte.st/docs/filtersets/reference/)、[per-test overrides](https://nexte.st/docs/configuration/per-test-overrides/)。这是配置语义核对，本轮没有运行 nextest 配置解析器。

## 2. 时间窗确有扩张，不应写成完全同预算

原六个独立 fixture 场景被组织在两个测试函数中；新版本组织为六个测试函数。每函数仍继承原 30 秒慢测提示、两周期终止，即 60 秒，以及一次 retry。

| 范围 | 原组织 | 新组织 |
|---|---:|---:|
| 六场景首次尝试的名义测试窗口之和 | 2 × 60 = 120 秒 | 6 × 60 = 360 秒 |
| 各一次 retry 也全部用满的名义窗口之和 | 240 秒 | 720 秒 |
| Full Agentd gate | 7,200 秒 | 7,200 秒 |
| formal normal | 36,000 秒 | 36,000 秒 |

上表是测试配置窗口之和，不含终止开销，也不等于实际总墙时。独立 fixture 的生命周期和调度因此改变；不能把旧 2 个函数和新 6 个函数的聚合额度说成一样。作者协议与 HANDOFF 已明确披露，故不是未告知的放宽。

三个真实 fleet 测试被同组串行，仍各执行原完整场景。该调整针对跨进程调度；原日志不能证明每个超时都只由争用引起，也不能保证 R5 会成功。此次审阅没有作这类推断。

## 3. 真正的 codex-cli 构建先行

完整 R4 stderr 中，三个指定 native capture 测试各在两次尝试中报同一类 `codex` 二进制缺失，合计六条。R5 先运行原源码的 `cargo build --locked -p codex-cli --bin codex`；它不供应 stub，不下载另一个测试 binary，不改 production helper。

独立核对 CLI manifest 的 package/bin/build 定义、main include、build identity 与原 helper 调用接口。声明的 82 份 CLI 源条目全部属于原研究闭包；48 项普通 path dependency 加 1 项 build dependency 的 manifest 路径，独立从 CLI/工作区 TOML 得到，与来源清单一致。这证明来源成员关系，不证明所有传递依赖已经编译或可离线取得。

两个原来未收的依赖 integration fixture 仍是原闭包的显式排除；这个 `--bin codex` 目标不选择依赖包的 integration tests。没有补造这些字节，也没有把研究闭包叫作整个仓库。

成功 build 之后，控制器才从固定 `source/codex-rs/target/debug/codex` 读取完整可执行原字。它核 regular、owner、可执行、非空、完整 EOF/SHA 和读前后 descriptor；正常 Cargo hardlink 在这个二进制专用门中允许，源码仍用原严格单链接门。整个声明源闭包在 build 后重新核同。

只有 full Agentd gate 获得 `HEPTA_COGNITIVE_TEST_CODEX_EXE`，且只能是刚保存的真实 binary descriptor。原 helper 本来就支持此显式路径，然后真正交给 Agentd/driver；没有新增替代捕获路径。完整测试前后 binary descriptor 必须相同。两个 fix gate 不添加这个覆盖；原继承环境值另保全，`CODEX_SANDBOX*` 未改。

现有 Cargo cache 可复用，因此不宣称所有依赖 fresh rebuild。原 build identity 仅接受显式 release SHA/dirty 输入；控制器保存这些环境观察，不制造“干净发布”身份。实际源码/二进制身份以完整闭包和 build 产物记录为准。

## 4. 10,480 条来源闭合与三文件应用

独立比对 root 已完整取回的两个原闭包：10,476 个研究源条目，外加 3 个既有 lifecycle 增补及原 `docs/modules/MODULES.json`，恰为 10,480。旧 14 个 tracked changed paths 中有 3 个是上述增补；因此 10,465 个未改研究成员逐条 mode/size/Git blob 与 R4 实际闭包相同。

三个 R5 preimage 都是原研究中已有、且不属于旧 14 路径的文件；其 SHA/字节/Git blob 等于 R4 实际原件。R5 应用后 17 个 tracked changed paths，唯一声明 untracked 仍为原 MODULES。不是重置 baseline、再放宽成任意工作树。

控制器在变更前还要求：固定派生 HEAD、无 remote、原完整 status/diff、工具路径/工具原字/toolchain 原字、全部 package 原件和每一个源条目符合旧 actual。Git 调用仅做读取，关闭可配置 hooks/fsmonitor 等，拒绝继承的 Git 路由变量；无 commit、ref、index、checkout 或 reset 写操作。

每项旧字、新字及整份差分在首次替换前 durable 保存。临时文件 create-only，固定 0644、owner/group/single-link；替换通过持有的目录 fd 完成，两个目录 fsync，父目录身份和实际读回再次核验。部分替换失败保留其真实前缀，不自动回滚或重试。

应用后逐一重读所有 10,480 条，确切变化集合必须只为这三条。后续每 gate 保存 17 个 changed paths 和 MODULES 的全字输入。全量 closure 是执行时 admission；本同行只读本地真实描述符和相关原字，没有代替 root 远端逐文件核验。

## 5. 旧失败保持失败，剩余门没有被换成小测试

本同行独立解析已保存完整 stderr，核出 334 个唯一终态序号：326 PASS、3 FAIL、5 TMT；与结尾 6 skipped 的总结一致。owner 完整原 stderr 的 12 PASS/328 skipped 总结也相符。只解析保存数据，没有重新跑测试。

R4 真实 job `1a2be68a4bc-49c7-cac8` 的 result 仍为 failed；owner PASS、full Agentd exit100、两个 fix 未运行。原 fmt/prepared PASS 与 owner PASS 单列历史，不把它们外推 R5 全包通过。

R5 先复制真实 R4 的 15 条命令 request/start/result、完整 stdout/stderr、gate source snapshots、diff 和 closure；结果 JSON 与保存 descriptor 必须一致。旧 `passed:false` 和错误字段不改。

新执行次序是 CLI prerequisite、**完整** `just test -p codex-hepta-agentd`、原 neuron fix、原 Agentd fix。owner-only gate 不额外重跑，但其测试仍属于 full Agentd package；不是只跑新增的四个入口。`just test` 仍通过原 `run-nextest.py`，并保留 `--no-fail-fast` 与原 package 参数。失败立即阻止后续阶段，不能只靠小子集通过取得 overall PASS。

后两个 fix 是原授权 `cargo clippy --fix --tests --allow-dirty` 路径。控制器保存其实际变化，并拒绝 17 条授权路径外的变化。若 fix 修改了测试后的源，本次不得把修改后字节声称已再次通过 full Agentd；以真实各 gate 输入快照和最终 diff 分别报告。`publication_ready` 始终 false，由 root 另审发布。

## 6. 资源、终止与保全

完整新 normal 除 `stdin` 和新 key 外，其余字段与旧 normal 逐字相同：desktop，`/usr/bin/python3 -I -B -u -`，36,000 秒，32 GiB，CPU quota200，nice15。key 为 `ndu-agentd-lifecycle-build-29c21622-v1r5`，输出是独立 `build_actual_v1r5`，旧目录不覆盖。

controller 维持 AS32 GiB、CPU33,000/34,500、alarm35,500 秒、core0。四 gate 的 wall/CPU soft 分别 7,200/7,200/3,600/3,600，child hard=soft+30、AS16 GiB；检查命令沿原小预算。log cap 为每 gate 合并 256 MiB，保留原最多一个 65,536 字节读取块的超量规则。

这些 RLIMIT 是各进程额度，不能相加解释成所有后代聚合 CPU/AS 上限；formal normal 才管理整个 job envelope。没有从这张预算表推导“必定按时完成”。

原 `run_command` 的 stop 对已创建 owned process group 尝试 killpg，不要求 leader 仍 running；wall/log/监督异常之后有五秒有界 drain。EOF 不完整、返回字节与写入字节不合、关闭错误或非零 exit 都不能 PASS。没有默默扩大 timeout，也没有未知结果换 key 再试。

正常异常路径保留 request/start、所有收到的流原字、错误和最后可完成的 status/diff/closure。外部硬终止、SIGXCPU 或 controller 的硬 alarm 可以只留下已经 durable 的前缀；协议没有承诺这些情形必有完整 final receipt。它们也不能被解释成成功或正常 cancel 已经关闭所有后代的证明。

## 7. 独立元数据核验与限制

独立脚本只使用标准库读取、哈希、JSON/TOML、ZIP CRC/EOF、AST/compile，不 import/exec 候选。最终 **10,785 条元数据关系通过**：27 payload/28 ZIP 全字、嵌入 base64 ZIP、635 行非嵌入控制器投影、normal stdin、三个 Python AST、完整旧闭包/三路径差分、全部场景主体及 TOML、CLI 路径成员、原 334 终态序号。

首次同行脚本在比较旧 capture 前缀时少消费一个空行，产生自身断言失败；查明是 inspector 分隔符错误后只修同行脚本，随后完成上述核验。初稿源码及该失败记录原样保留在 `metadata/`。这不是 R5 执行失败，不伪报为候选 actual。

主要可复核产物：`metadata/INSPECTION.json`、`INPUT_PINS.json`、`AST_ONLY.json`、`R4_TERMINAL_RECORDS.json` 和 `inspect_metadata.py`。检查数量是保存字节/结构关系数量，不是测试案例数。

## root 实际放行仍须读取的结果

本同行不要求更改当前冻结包。root 仍需由真实 normal 回执确认应用、真实 CLI build、full Agentd、两 fix 和完整关闭的实际结果；下一次 full Agentd 的枚举数及超时结果也要读原流，不能由“新增四名”预填。

成功后的发布依据应含最终 source closure、实际 gate 输入快照、actual binary pin 和全部原日志；失败时保留新失败与 R4 历史。不存在从本 source-only 结论直接跳到 Agentd correctness 或用户目标全部完成的结论。
