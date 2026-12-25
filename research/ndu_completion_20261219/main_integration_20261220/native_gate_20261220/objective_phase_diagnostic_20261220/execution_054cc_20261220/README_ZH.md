# 054cc 执行规格：workspace 归档与 phase 冻结

**workspace 原脚本已执行并 exit 0；phase 尚未上传或启动。** 本目录在 workspace 完成后归档其 driver 与规格，同时在 phase 运行前冻结两例诊断。它不是 phase 测试结果。

[EXECUTION_SPEC.json](EXECUTION_SPEC.json) 保存私有准备快照的脱敏投影与当前分阶段状态。快照内部 `prepared_not_submitted` 保留当时的历史值，不代表后来已执行的 workspace 门仍 pending。[RESULT.json](RESULT.json) 分列静态审阅、真实 workspace 回执和未执行的 phase；[IDENTITIES.json](IDENTITIES.json) 绑定文件身份。

## 精确源码

来源固定为 commit `054cc78a4c32295b627f464f465b5c44ebefd54d`、tree `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。两个 driver 均按原字节复制，EOF 换行完全保留。

| Driver | 字节数 | SHA-256 |
| --- | ---: | --- |
| [V2_054CC_WORKSPACE_MANIFEST_GATE_DRIVER.py](V2_054CC_WORKSPACE_MANIFEST_GATE_DRIVER.py) | 3,624 | `b64514cacdc46d9c6fe9452730a6dae4d25033b8ba9f0beaf9fcc3495fb1e9e3` |
| [V2_054CC_PHASE_DIAGNOSTIC_DRIVER.py](V2_054CC_PHASE_DIAGNOSTIC_DRIVER.py) | 12,213 | `afa3bff2c32a70663f194fe240f85da51348625b4555beee3ce30d569e8e6791` |

## 已完成的 workspace 门

原 job `1a2934bec15-774e-c39a` 为 exit 0，stdout 1,927 B、stderr 0 B，输出 complete/durable，未超时或取消。原脚本子进程 wall time 为 **0.833831334952265 秒**，不含完整远端提交与日志回收。

driver 执行原 `.github/scripts/verify_cargo_workspace_manifests.py` 一次：6,527 B、SHA-256 `a19465b7d04985a1ed127c34f32e7f4776bdd8bbbe3fefdd8b2d1564770994f1`，设置 `PYTHONDONTWRITEBYTECODE=1`，保留原 `cargo metadata --locked --offline --no-deps --format-version=1`。这是 metadata 门，没有 build 或 Rust 测试。结果记录 **223 项输入前后不变**。INPUTS 的完整 38,163 B 尚未在本归档取回，此处只引用原结果中的 SHA `004d68fe049595e4563b8011def327a019a36732679e198c1e8afecd42a0fe06`，不声称已逐项本地复核。

## 未执行的 phase 协议

沿用原[计划](../PLAN_ZH.md)、[前后清单](../SOURCE_MANIFEST.json)、[静态检查](../STATIC_CHECKS.json)与 18,144 B 的原 overlay `965f82c0cf016afa2dbc74cf04349ecf0fde4a08a0530306683fc2dca95b47f4`。三个既有前像已另与 054cc Git blob 核对一致。

phase 先核对固定 054cc 的 **493 项源清单**、clean 状态、lock、已完成 helper receipt/实际二进制，以及两项未插桩门的来源/身份记录；再新建独立 shared clone。原未插桩 checkout 保留。原 patch 经 check 后只应用一次，必要 scoped fmt 后四个文件必须仍精确匹配已批准的 after SHA，dirty path 必须恰好三改一增，才会运行测试；插桩清单为 **494 项**。准备动作是显式 required step，没有藏进 assert 副作用。

helper receipt 绑定 SHA `53c6b2c231d264db40f0b5db82d6da218ebc3f10f10fc96483b2642afccda1de`；observer 固定 `ab3ff2d60217b415151d9054d45da0ac299a38ff118a6e717f3bc6bdfe3aa92b`；原 launcher 固定 `45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127`。phase 结束后再次核对插桩源、helper、observer 与原未插桩源。

package 固定 `codex-hepta-agentd`，选择器仅为以下两个完整名称的 `test(=...) | test(=...)`：

- `authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay`
- `authbus_dispatch::tests::objective_input_tests::replay::objective_input_replay_keeps_real_provenance_and_current_explicit_permission`

保留 `--test-threads 1`、`--retries 0`、原 capture、原 watchdog（30 秒 period、terminate-after 2）和所有原断言。nextest 唯一输出增量为 **`--success-output final`**；没有 `--no-capture`、新 signal handler、超时增加、重试或筛选放宽。完整 argv/env 见执行规格，私有路径用角色占位符表示。

原补丁保留 92 个 assertion/panic 宏、fixture 数量、await 与 durability；**226 条**是完整正常路径的静态潜在标记数，不是实际日志数。计时和 stderr 写入有观察开销，嵌套阶段不能直接相加，缺失 end 不能独立证明死锁。

顺序规格为已完成 helper → workspace → 未插桩 infer pair → 未插桩 signed regression → 独立 phase。phase 要求前两项测试门有固定来源/身份结果，并不要求其返回码为 0；那些真实结果单独保留，本目录不重分类。

`raw_just_returncode` 与外层 `driver_requested_exit_code` 分列，后置身份失败可使外层返回 3；准备失败不能冒充用例断言失败。实际用例数量、PASS/FAIL/TIMEOUT、耗时和标记均待真实回执。本次仅静态阅读/AST/身份核对和归档，未执行任何 driver。以后插桩 PASS 也不能改写原 331 的 TIMEOUT 或未插桩 054cc 的结果，不能自动闭合原超时根因。phase 由 root 在公开协议发布确认后另行执行。
