# 历史 Rust 全量结果的身份核对

2026-12-09，只读核验。没有新 Rust 测试、远端调用、源改动或历史结果改判。

## 不能混写的三个记录

| 记录 | 真实输入身份与已核结果 | 本轮结论 |
| --- | --- | --- |
| 干净 main 全量 | revision `494689d10dde0883f9140b9ed6c42f1c97833fac`，tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`；49 包默认 features，3,577 执行、3,572 通过、5 失败、28 skipped | 原记录明确 `source_edited=false`，`just test` 返回 100。不能改称 4,070 项。 |
| 043f 第一次组合全量 | source-only commit `31932cc3398f709b028aef4127f94fdfb36a92ff`，tree `7c25dea08dbc2f50b13817ddf58f753a9a28d5e9`；4,070 执行、4,056 通过、13 失败、1 超时、31 skipped | commit 的实际 parent 是 `3ade4c445f1994baae54ef4988320e32a5e3a98a`；另有 59 源码/策略覆盖与九份资格子树。它不是干净 main494。 |
| 043f 后续摘要 | `8c728bf784c878dd2e7fea5cd66fe2508d843331` 的 `FULL_AUDIT_2347.zh-CN.md:15` 写 4,064 通过、6 失败 | 尚未定位这一轮的 source pin、原 stderr/JUnit 和六个精确失败名。不能用首次 14 项代替最终六项，不能把 #8259 的六项交接通过当作这些失败已修复。 |

本轮新的 `7b19 + CellSplit` 49 包结果必须单独保存，不能与上述旧结果拼接。`7b19` 相对 `494` 是 **78 新文件 + 1 allowlist 文件修改**，共 79 条路径差异；产品源码相同不等于测试环境和候选补丁也相同。

## 原件路径与 SHA-256

下列 `A`、`B`、`C` 是读取时固定 Git commit，不是浮动 branch：

- A = `211dee7384275f10d68d3e6bd084ce20dde3a17a`，既有 native fixture 修复分支。
- B = `3800b69c2a370761d305ebcacff9846ae24ef136`，保留 #8240 首次组合原件及 #8259 交接原件的分支。
- C = `8c728bf784c878dd2e7fea5cd66fe2508d843331`，043f 报告分支。

| 固定对象内路径 | 大小 | SHA-256 |
| --- | ---: | --- |
| A:`experiments/native_fixture_short_root_20261208/original_main49/RESULTS.json` | 17,454 B | `9a8e72a33e420013329fe172a3fea5fd53d0edceff2a109c7db8bfa9e9c569d6` |
| A:`experiments/native_fixture_short_root_20261208/original_main49/FAILURE_EXCERPTS.log` | 31,287 B | `4446df266afd99ad9e8a1b10dcdc9eaee7d802c6bb794140e28a3a8afdb9becb` |
| B:`qualification/cell_chain49_20261208/EXACT_COMPOSITION.json` | 22,607 B | `10a546a91c67968d6d3a5280bcf5d73cc8a2e89aff1682c99d10b47a261d37ce` |
| B:`qualification/cell_chain49_20261208/FIRST_GATE_RESULT.json` | 7,345 B | `1fc3e3c5bd2ed5349f62fd958ed260b08d5230b2ada2ea7b7910c5e2a2a761ee` |
| B:`qualification/cell_chain49_20261208/FAILURES.json` | 18,907 B | `bc8c9e8cd66726e19cdceb9ff2d5b04eb841fe1d01b9e386248fc200152c7452` |
| B:`qualification/cell_chain49_20261208/native-49-originals.tar.xz` | 3,099,600 B | `910e835ce47db17a059aacd099bde4b5638065240df204133f61d33d675e54d8` |
| 上述 archive 的 `seal-v2/actual.junit.xml` | 848,659 B | `e53b2a244adc96ed63a75424c69f8f6730b54716832f1b46e747f366e0a47f27` |
| B:`qualification/registered_controlled_neuron_20261209/PUBLISHED_SIX.json` | 6,816 B | `a20a52ce055dc5e80160f7904899301a135b7d073e24a52a06f486bbac526885` |
| C:`qualification/cell_rsi_evidence_20261209/FULL_AUDIT_2347.zh-CN.md` | 145,166 B | `391781501385e69ce8dc2317ad8f89b90c5106ed9954df1f8bab1bfb6e699199` |

干净 main 的两个 `RESULTS` 路径实际上是同一 Git blob `e5cc032fbcbfc35225fc7bf3d4351fd54f116c63`；另一个位置是 A:`experiments/native_paired_fixture_dwarf_20261208/root_reviews/MAIN49_V5_RESULTS.json`，不能把两份路径算两次实验。该结果记录原完整 stderr 607,358 B、SHA `eafa899195d0d417db9e6434de51c6f9177a172e8e3964389c96e6fca25a5dbc`；现有 excerpt 不是完整 stderr。

首次组合原包共 63 个成员。本轮实际解析 JUnit 得到 4,070 testcase、14 个 failure 元素；Nextest 将 `ten_thousand_deltas_are_bounded_and_final_is_exact` 的 timeout 也编码为 failure，故与原摘要 **13 failed + 1 timed out** 一致。原 stderr SHA 为 `b01df6b836b92150564a63135c839515d5e7d2ae5dfaf7a1476bd5d5b1f59444`。JUnit 的 `skipped=0` 只覆盖进入这份 XML 的执行集合；Nextest 摘要的 31 skipped 不应被改写成零。

`PUBLISHED_SIX.json` 自己明确绑定源码 `ca2679121659b16c317915f4c8731b659a5356b0`、job `1a258efd396-e37d-2005c`、6/6、零重试、单线程。这是一组受控交接用例，不是 49 包的六个历史失败。

## 失败原因和已有修复的边界

干净 main 五项是 Agentd 的 `actual_driver_captures_censored_evidence_and_recovers_cancelled_reply`、`actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends`、`cold_history_preserves_outcome_ack_without_claiming_relation_admission`，以及 Supervisor 的 `five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash`、`two_real_pairs_restart_one_without_peer_pid_churn`。前三项明确 SQLite 778，后两项明确 OS 122；原分支另有私有文件系统配额诊断和修复后的限定结果。

首次组合额外包含 worker-host 缺 CLI/零 mock 请求、matrixd 的 `Unavailable`、matrix-store 的 60 秒 timeout。错误类型不能自行外推为唯一根因。后续 4,064/6 摘要仅描述共享回放、五进程升级、控制读取、两个持久终端和带围栏重启；缺原件前不指定这些描述对应的精确测试。

既有 `211dee...` fixture 修复已在独立 `7b19` worktree 准备八文件字节相同的集成候选，完整来源与限定历史结果见 `/workspace/scratch/ef27b88c9cac/hepta-native-fixture-integration/qualification/native-fixture-integration-20261209/README.zh-CN.md`。它不是本轮原创，也还没有本轮 Rust 行为结果。source patch SHA `58faf3362a9adfb0259c231a5f6a0969a7d91b51a7ba042ac7688eb7e72deb15`。

本轮读取清单：[HISTORY_RECONCILIATION_READS.json](HISTORY_RECONCILIATION_READS.json)，SHA `6df6a22e82ab0e8e0eb42a20aa34626115ac29e89896107f1f5b8e600aa9359b`。原包 JUnit 解析记录：[HISTORY_RECONCILIATION_JUNIT.json](HISTORY_RECONCILIATION_JUNIT.json)，SHA `688e4d8614b4cb8df1bd2d038e41793e7422fa53049810c2a760b5529fc79a13`。这两份是只读核验结果，不是重新运行原测试。
