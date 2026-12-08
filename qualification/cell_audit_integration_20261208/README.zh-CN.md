# 组合源码验证与 Cell CI 计数门修复

## 具体问题与变更

普通阶段输入修复、数值修复、cohort 绑定各自通过检查，并不能证明它们放在同一源码树上仍兼容。本分支以 #8204 的 `99e6f229866c6291dd63bb34fa30d5ffb23a5ea5` 为基点，逐字引入 #8202 的 30 个路径与 #8206 的 15 个路径；8 个既有 cohort 路径的基版本逐 blob 验证相同。冻结提交 `eff311c053e49480a69bd58cbfbc5a3299b5d599` 在执行前已建立。`PLAN.json` 保留其执行前状态，不回写成功。

最终另改 CI 的一处数值：同一个 Cell unittest 命令的 minimum-tests 从 9 提高到 21。现在 Model 模块独自已有 10 个测试；旧门槛可能在整个 owner/semantic 集成模块缺失时仍接受成功。测试模块、断言、模型/Replay 期限均未放宽。

## 原生 gate：保留每次真实结果

| 运行 | 源码与包选择 | 实际结果 | Nextest 测试时间 | wrapper 时间 |
| --- | --- | --- | ---: | ---: |
| v1 | 四个原定 crate，完整 lib | 581 run；573 pass、8 fail、1 skipped | 85.678 s | 496.334453 s |
| v3 | 短 TMPDIR，仅 Agentd，原 8 例 | 8/8 pass，313 skipped | 4.548 s | 43.539957 s |
| v4 | 短 TMPDIR，恢复原四 crate，原 8 例 | 7 pass、1 fail，574 skipped | 41.179 s | 165.261599 s |
| v5 | 原四 crate、同源码/期限，单例串行诊断 | 1/1 pass，581 skipped | 6.337 s | 8.644758 s |

四 crate 是 `codex-hepta-agentd`、`codex-hepta-intelligence-eval`、`codex-hepta-intelligence`、`codex-hepta-shadow-qualification`；均通过实际 `just test`，`--retries 0`。598 是执行次数；原完整 gate 的唯一测试名称数为 581，不能把重跑算成新增科学样本。

v1 的 8 个失败均为 Unix socket 路径超过 SUN_LEN。首次修正后 source guard 又发现 Nextest 生成的 `target/nextest/local/junit.xml` 被纳入临时 Git index：仅此一项新增，先保留原文件再将它移出源码身份；没有删除产品变更。v3 通过，但包选择缩成 Agentd，可能改变 Cargo feature unification，因此不能单独用它覆盖四包 gate。

v4 保留原四包，出现真实 `shared Replay consumer deadline`：既有学习链在 10 秒协作式消费期限内未完成。v5 保留 10 秒、原四包和原源码，只隔离这一例，记录主机 pressure、保留已有测试提供的制品报告，实际通过。其本地确定性教师 pipeline 用时 5.162739069 秒，实际训练阶段 0.718487369 秒，包含一条 training 和一条 retention 数据。主机 telemetry 只描述 v5 时段，不能反推 v4 的故障原因。

因此，581 个原 gate 名称在原四包选择下分别有通过记录；没有一次全量并行全部通过的结果。并发负载下的期限可靠性仍是明确限制。测试实际改变了本地开发 read/wait 行为并检查撤回，不能据此声称语义 encoder、独立任务收益或 RSI 已成立。

## Python/CI 正负对照

实际原始 `hepta_ci_exec.py` 在干净的隔离 Git fixture 执行，260 个脚本的 Git subtree 精确为 `a1bb962c15cae305b5e992d44c9e55e6be657d1f`。fixture commit `e7264695da55d3f0c399915c7383e430635efe5f` 只表示机械验证快照，不冒称 GitHub 的 `eff311`。

完整两个模块实际 21/21，底层命令与包装器均退出 0；只保留 Model 模块实际 10/10，底层退出 0，但包装器因未达到 21 退出 1。wrapper 时间分别 0.984511768、0.851602890 秒。共 31 次测试执行，21 个唯一案例；旧门槛会接受 10 的说法只是 `10 >= 9` 的静态推论，没有谎称实际重跑旧门槛。

## 机械检查与原件

真实 `just fix` 对四 crate 执行，wrapper 248.121407 秒、退出 0。Clippy 顺带改动三个无关旧文件，完整 diff 保留，随后逐字恢复；再次确认产品子树等于冻结版本。真实 `just fmt --base` 最后执行，wrapper 含后续身份核验 6.281914 秒、退出 0；这一差异仅为 YAML 行，没有语言格式器被选中。原始 13 个历史 Rust 格式冻结条目逐 SHA 验证，未清空或修改 manifest。没有在格式处理后重复行为测试。

`native-evidence.tar.gz` 含 58 个成员：57 个明确选定的原始记录/runner/日志及总 manifest；SHA256 为 `456d4d0119824164a94bd4e51e8490a5efa78a50539feb579413bb40997ad3ad`，169,991 字节。保留准备阶段两次失败、源码 guard 失败、v1/v3/v4/v5、fix/restoration、fmt；不包含缓存、target 或测试夹具私钥。Python 包保留原 CI 记录及 log，不只保留汇总。

## 范围与剩余问题

这是三条已发布分支的兼容性检查以及更严格的 CI 最小计数；未包含之后发布的 #8215 Neuron owner bridge、#8213 raw GoalError scalar feature，也未包含暂停的 seal 草稿。没有执行全 49 Hepta crate gate，没有新外部模型前向、独立科学任务族或生产部署。现有 unit tests 内部确实包含 toy training，未全面计量，不能标成 0 次训练。所有 PR 保持草稿，未 merge。
