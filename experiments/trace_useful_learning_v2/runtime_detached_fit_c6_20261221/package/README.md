# C6 detached readout fit：最终源码与真实验收

本包交付固定 g1 anchor / 实际 g2 readout → g3 候选的后台拟合接口、六项真实 owner 集成测试，以及原失败、修订和限定 fix/fmt 的完整证据。主说明见 [C6_DETACHED_FIT_REPORT_20261221_ZH.md](C6_DETACHED_FIT_REPORT_20261221_ZH.md)。

## 源码

[final-source-v1/FREEZE.json](final-source-v1/FREEZE.json) 固定 8 份最终 after 文件；[INSTALL.patch](final-source-v1/INSTALL.patch) 相对 codex `8006f2bae3ad16ccbaa6396b8f65db856a09c2d4`。可按 stage1-production / stage2-tests 两个互不重叠的补丁审阅，完整补丁包含两者。完整 tree `978a4f1e6a9b3b2cfeb49ce4326472493fb66f04`，codex `41ad1330a70f779c4076d122af4e04ab439872fb`。

## 实际资格

- V1 完整 normal just test：84 PASS / 1 FAIL / 4 ignored helpers；唯一失败执行两次（TRY 1 / TRY 2，含一次自动重试）。
- V2 只修真实 foreign-owner fixture：1 PASS / 88 skipped；生产六文件与 V1 完全相同。
- 两轮 85 个不同用例的最后通过见 [日志派生台账](CASE_LEDGER_DERIVED_FROM_LOG_V1.json)，不能表述为单次 85 PASS。
- scoped fix 与 fmt 均 exit 0；最终源码相对已测字节只有记录的机械变动，按 AGENTS 未再跑功能。
- 首轮 native JUnit 在捕获前被覆盖，原件缺失已明确；第二轮 native XML 原字保存。所有失败 stdout 保留，不伪造首轮 XML。

这是同 owner 实际 worker 生命周期与推理并行的功能资格；不是跨平台、多机、全 Cell 安装、g4 或训练加速资格。源码与 evidence 的完整文件 SHA 清单在 PACKAGE_MANIFEST.json。verify_package.py 仅核字节、Git blob/模式、补丁 after 身份和报告本地链接，不运行 Rust、模型或训练。
