# 两次真实 Rust 工程失败：原件接收与根因

## 结论

两份完整 ZIP 已从正常 GitHub artifact 接口取回，逐成员 CRC/size/SHA256/Git 身份与全部 gate manifest 对齐。
这两次运行都完成了编译；随后实际测试已有失败，并被 1200 秒命令上限终止。fix/fmt 均未启动。
原件支持修复工程入口，不能据部分通过宣布完整 crate gate、private V2 或自然训练目标通过。
本次只读取/解析原字节、正常 Git 查询和 create_blob；没有执行科学、候选训练、Rust 测试、H 或修改 refs。

| 项目 | Observed owner | Cache V2 |
|---|---|---|
| Run / job | 50333844087 / 155268275297 | 50335953407 / 155275664316 |
| Engineering event | 81982937f3ab88310bc038e6f7dc157b77dadd30 | 8687748d87620f2c0604042990a032e5fad609af |
| 固定 source | fc6733d6e51548528c5a2c9a9ea077eecc23f677 | f6c34307bdd884b577783bac6e5617779eaaaae9 |
| Artifact | 17255261827 | 17256310336 |
| 完整 ZIP bytes | 1255716 | 1021398 |
| 完整 ZIP Git | 23900943cae6af27b3086990c0ce92044c989cca | 467954673b17494d8959e0a5f6f11ad9cb6d0455 |
| ZIP SHA256 | 5a352957b747379a6e311682f1cf200e953e212d2d836bfa758bb97e1e651ef0 | 8c714eefbe22e33076da6f2ce28864a64e20ee865b9f6771fcf775ad6e9669f9 |
| 成员数 / 解压 bytes | 275 / 5076692 | 194 / 3992887 |
| gate manifest entries | 269 | 188 |
| Cargo 实际编译日志 | 18m25s，成功 | 19m46s，成功 |
| 实际 JUnit case records | 315 = 288 pass + 27 fail | 201 = 200 pass + 1 fail |
| 日志完整目标数 | 389，另记原 profile 6 skipped | 236，另记原 profile 1 skipped |
| 因信号未执行 | 74 | 35 |
| just_test elapsed / exit | 1200.0756530761719s / 143 | 1200.0515840053558s / 143 |
| 父回执状态 | timed_out；group_absent=true | timed_out；group_absent=true |

## 可确定的错误

Owner 的 27 个失败记录中，23 个原 failure 明确写出 `path must be shorter than SUN_LEN`。
实际 TMPDIR 是 `/home/runner/work/_temp/ndu-owner-observed-engineering/gate/work/tmp`。
fixture 再加 `.tmp*/fleet/run/*.ctl` 后，绑定真实 Unix socket 失败；这是实际回执，不是仅按路径长度猜测。
另外 3 个 native terminal capture 集成测试明确 `NotFound { name: "codex" }`，回退目标是本轮 target/debug/codex。
第 27 个 `runtime_codex_product_caller_commits_one_authorized_terminal_turn` 只有 wiremock“预期1请求、收到0”的原错误。
该条保留为单独未归因项：源码先 mount mock 再等待 fleet ready，能解释早失败时 mock 的后续报错，但原件没有独立展示其底层错误，不能据此断言就是 SUN_LEN。

Cache 的唯一实际 failure 是 `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`。
两次原 profile attempt 都明确缺少 codex binary，路径在本轮隔离 CARGO_TARGET_DIR/debug/codex。
不存在本次新增 Rust compiler error；原 include_str docs/modules 缺失已不再阻挡这两次编译。
两次 test cap 都包含冷编译，实际冷编译几乎耗尽 1200s；timeout 后 nextest 正常留下部分 JUnit。
不能把被信号终止的当前 test、未运行尾部或 profile 排除项算成失败断言已修复、通过或额外取消任务。

## 部分结果的精确范围

Owner 的原 native durable owner→fit→publication/load/use fixture 有实际 PASS，耗时0.550s。
Owner JUnit 没有 Bellman testcase，因执行序列尚未到达；68 项 Bellman 未在此门完成。
Cache 新增的5个 cache_v4核心测试及 `cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation` 均有实际 PASS。
这6项只绑定 f6c343；整个双crate gate 仍失败，fix/fmt 无实际调用。
JUnit root 的 skipped=0 指其实际写出的完成记录；stderr 的6/1 profile skipped 与74/35未执行是另一口径，二者均原样保留。

## 原件与源身份

对 owner 275、cache 194 个 ZIP 成员全部读取；CRC、声明大小及每成员 SHA256/Git 均独立计算。
每份 artifact 是 gate manifest 的269/188件，加 manifest 自身1件，加5件外层 setup/workflow。
两个 workflow metadata checksum 文件引用远端绝对路径；按唯一 basename 对原 workflow_steps/context 完整字节验证，不要求本地存在该远端路径。
每份29个命令的58个原 stdout/stderr 身份与回执逐项核对，所有已记录 owned group 终态均 absent。
每份 source 的57/30个 pins 在 original/before_test/final 三处逐字相同；两个 final snapshot 都 clean，实际 patch 为空。
回执 `test_source_unchanged=false` 是成功分支未到达时的初值；它不是源改变的证据。独立 final snapshot 已核无改动。
两份 just_test stdout 都为空；stderr 分别314077B与151317B完整保留，没有靠 workflow success/failure 位代替读取。
rusage 原快照仍保留，不能据很小的 self/reaped CPU 数推算所有后代总 CPU；不声称 aggregate CPU 或物理 RSS 限制。

## 当前 private V1 的已确定影响

冻结 helper `f004129a8b99afd5eaf2db4756a3f0481f1fc0fb` 第298–299行仍用 out/work/tmp，第333行直接测试两crate，没有预建 CLI。
workflow `5865a34a4ae89552e0b9fb49d3fb5d19018c8f0d` 的 out 根更长，且 test 仍1200s。
因此 private V1 复用了已观察到的工程输入/预算缺陷；增加产品源码并未修复它们。
run50354880829 于2026-12-18 18:37:02 UTC及 ROOT 后续观察仍 queued；本代理没有取消或重发它，ROOT 的合法取消尝试也未完成。
新独立门候选采用短 mkdtemp、同source/target显式构建codex、真实版本/完整hash和新的有限预算。旧门及旧失败原件不被修改。

## 纯收件程序与保留的失败

最初固定目录 full reader 已成功生成两份完整接收报告。
为了 ROOT 可在独立输出目录复核，又提供参数化 `verify_failed_gate_archives_v2.py`。
该最终60行程序直接固定两个平台 ZIP SHA，保留成员/manifest/源/stream/JUnit 全部核对；只运行 stdlib 数据解析。
其首次参数化草稿因 `expected` 同时被用作输入表与 manifest set 而报 TypeError；草稿原字节、实际退出1与原 traceback 均保留。
只把该局部变量改名后，最终 reader 实际 exit0，两报告 bytes/SHA/Git 与先前成功报告逐字相同。
另一次选择性打印诊断曾因 regex 转义报错，并非原 CI 或 CRC 失败；其工具输出单独记录。
没有因这些接收程序问题重跑 CI、模型、RNG、训练或 Rust。
