# Route A whole Neuron CI：独立原始归档验收

## 结论与范围

**固定原源码的工程测试通过；fix/fmt 正常结束，但最终修改的源码未再次测试。** 独立数据核验 8,357 / 8,357 通过。接收器只执行 ZIP、CRC、哈希、JSON、XML、NUL 路径和 unified diff 文本校验，没有运行、导入、编译或 AST 解析归档内候选，没有 H 调用或 Git ref 修改。

CI run `50461949445`、job `155703320437`、artifact `17299893785`。ROOT 正常下载的完整 ZIP 为 17,797,414 B，SHA256 `64864f042bab06a2af9321aa799b2e572fbc2cb625cdf08d5cf46db726fd295a`。1,856 个成员全部读完，解压总计 41,098,841 B；逐件 CRC、size、SHA256、Git blob 均核同，无重复名、路径穿越或符号链接成员。

固定 source `fb486b6ae05b0fca18f63914ab0960d9a5977bbf`，tree `38f952f06ba1013f982650f7ca23da8ef94f9914`，engineering event `9da74f18f48a94dda269aa84523d6ff32e26a1fe`，format base `d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a`。RUN、receipt、原 git stdout 与 workflow context 一致。本次核保存下来的证据，没有另行现场认证运行机状态。

## 全部测试及源码身份

JUnit 63,883 B，Git `84cdfa1cb12539042489dc0a6c08c732af80f80b`，SHA256 `087663cd95cf708a521d378c32d114f6e943ff336d22f4a4957354ae1eb229ee`。独立枚举 320 个唯一 `(classname,name)`，没有 failure/error/skipped 或重试结果节点。

| 实际 binary | 用例数 | failure / error / skip |
|---|---:|---:|
| codex-hepta-neuron | 301 | 0 / 0 / 0 |
| codex-hepta-neuron::hcsn_pen_phase | 4 | 0 / 0 / 0 |
| codex-hepta-neuron::hcsn_qvi_golden | 4 | 0 / 0 / 0 |
| codex-hepta-neuron::hcsn_qvi_trained_predictions | 1 | 0 / 0 / 0 |
| codex-hepta-neuron::hcsn_shadow_readout | 7 | 0 / 0 / 0 |
| codex-hepta-neuron::plasticity_allocation_probe | 3 | 0 / 0 / 0 |

26 required 全在指定 binary 中唯一命中。独立接收器按完整名或严格 `::` 后缀匹配，与 helper 的唯一末段叶名命中同一对象；每条 fixed source binding 的 Git 身份和唯一函数声明文字也核同。完整测试 stderr 128,594 B，恰有序号 1..320 的 320 条 PASS，全部 binary/name 与 XML 一致；原汇总为 320 passed、0 skipped，没有观察到 FAIL/RETRY/SKIP/TIMEOUT 状态行。

原 nextest profile 仍允许默认一次重试；本次日志没有观察到重试，仍保留 `all_attempts_success_claimed=false`。逐用例子进程的 `300 filtered out` 等不能误读为整个 crate 被过滤成一个用例。8 条 warning 完整保留：1 条未使用 imbl patch、7 条 cargo metadata package ID 警告。

282 source pins 唯一，总 6,187,333 B，全 bytes/SHA/Git 与原件一致；两份 engineering source 也匹配，receipt 的 284 verified pins 精确闭合。两份 pinned-tree 与完整 `ls-tree -r -l -z` 均完整按 NUL 核，源/base diff 正好 10 路径、5 Rust，未作文本行截断。Neuron 整子树 134 文件/105 Rust，其中 131 pinned；3 Markdown 仅有树身份，不冒称已收正文。必要 compile include 两输入均在 pins。

artifact_manifest 精确索引 1,850 件；加自身与 5 件外层原件正好 1,856，无未解释 ZIP 成员。外层 rustup 双日志、workflow context/steps 及其 SHA 清单亦核。原 scope 排除 work/target，因此不声称工具链或构建二进制完整闭包已收。

## 命令、快照与最终补丁

46 份 command JSON 与 receipt 行逐字段相同，双日志完整身份均核；顺序/时间/退出码/组清理/deadline 闭合。46 条均保存 exit0、completed、group_absent=true，无 command timeout。这是原监督记录，不是接收器再次查询现场。

| 业务命令 | 参数 | 实际 wall 秒 | 原命令上限秒 |
|---|---|---:|---:|
| just test | --locked -p codex-hepta-neuron --success-output immediate | 50.9876582623 | 1800 |
| just fix | -p codex-hepta-neuron | 17.5615024567 | 600 |
| just fmt | --base d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a | 0.3150720596 | 120 |

只出现一次 test→fix→fmt，无后续测试。原 job90分钟/gate79分钟/command4500秒与 build/test 单线程配置保留。publication 前 wall71.962066159秒，self＋reaped children CPU68.096775秒。self peak RSS27,140,096 B、child peak641,667,072 B不能相加成并发内存；未声称物理预留或 aggregate CPU OS硬门。短 TMPDIR 保存记录 `/tmp/ht-kb_d5i4z`、0700。

每个 snapshot 都完整列282文件；独立核其 before/after、归档正文、NUL status/changed/untracked、patch与原命令stdout。每个 unified hunk 已纯字节重建并与整个后像逐字比较。

| 快照 | 改动文件 | patch bytes | 原源码保持 |
|---|---:|---:|---|
| before_test | 0 | 0 | 是 |
| after_test | 0 | 0 | 是 |
| after_fix | 1 | 2069 | 否 |
| after_fmt | 5 | 60941 | 否 |
| final | 5 | 60941 | 否 |

after_fmt与final全部282文件及patch相同，各阶段无untracked，全部修改在许可的 `codex-rs/hepta-neuron/src/*.rs` 内。

after_fix原patch Git `c484fe0d83f5f820f1357be57c9d2337770a39b2`，SHA256 `781220768107a0d7af31215edb6a2034476ef3a17318f5667ff45fccc7da39c0`。日志明确3 fixes：`f32_word_cell_tests.rs` 两次 `state.clone()`→`state`，一次 `profile.stem.clone()`→`profile.stem`。这是测试代码所有权表达变化，不是零字节修改。

final原patch Git `872546f47e528819a72bc134042792235999eb0a`，SHA256 `8e5528c24a98d7d91ee30aaa950a0bb9e8893748b7b5b6b148cd39947814bb99`。它含上述修复及 `f32_word_cell_tests.rs`、`lib.rs`、`route_a_cell.rs`、`route_a_cell_tests.rs`、`sparse.rs` 五件格式整理；`lib.rs` 还重排既有 public re-export 顺序，故不能将完整差分称为只有空白变化。另一 agent 对两份 patch 作互补语义静读，另件保全；本接收器严格证明 patch 与实际后像相符。

`gate_passed=true` 表示原源码test通过、fix/fmt正常且范围合法/捕获完整；它并不要求最终worktree干净，也不证明后处理源码已测。保留 `final_worktree_clean=false`、`patch_requires_review=true`、`postprocessed_content_tested=false`。不能把320通过结论移植到final patch或别的commit，也不能从工程门推出科学质量、全模态系统效果或生产采用。

## 交付与复核方式

`verify_route_a_archive.py` 为实际执行的标准库纯数据核验器，不执行 archive 内容。`RESULT.json` 保存计数、26必需叶实际映射、命令和差分明细；`JUNIT_CASES.json` 保存320原XML属性；`SOURCE_PINS.json` 保存282源针。

`CHECKS.json` 保存8,357条判定，`MEMBER_IDENTITIES.json`保存1,856成员身份；对应 `*_GZIP_BASE64.json` 为无损传输封装，含解压前后完整bytes/SHA，须解码后再核原字，不能把索引当原件正文。`SELECTED_ORIGINALS.json` 指向实际原receipt、JUnit、RUN、五snapshot、关键命令日志、两patch与workflow原件。

数据验收器不做 merge、ref、后处理重测或下一实验执行。本报告成功范围是这份固定原ZIP的完整数据核验及原测试结果对应关系。
