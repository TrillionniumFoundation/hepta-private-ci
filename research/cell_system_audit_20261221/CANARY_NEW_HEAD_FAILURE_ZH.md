# Canary 新提交的身份失败与正常同步

日期：2026-12-21（America/New_York）。本记录保留真实失败，并说明后续恢复动作；不把重新推送写成完整 CI 已通过。

## 原失败

[架构 run 50944025590](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50944025590) 的 [base-merge job 157268083171](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50944025590/job/157268083171) 在第 4 步失败。根审计者重新读取了原 job 日志；错误发生于 2026-12-22 01:30:49.832 UTC，即纽约 12 月 21 日 20:30:49.832。

| 身份 | 固定值 |
|---|---|
| 事件 source | `f20712c54d9dc81a284d08dc4714d8e6e7784704` |
| 事件 base | `2d265dfebc52e9964534ae49fe9da7d3d7bc6b2e` |
| GitHub prospective merge | `11f0d5fa1ff80aa61dd70b1d5b23d976f9390655` |
| merge 第一父／实际 base | `c5f660f7bd908db0941070b63489372e15839760` |
| merge 第二父／实际 source | `f20712c54d9dc81a284d08dc4714d8e6e7784704` |
| merge tree | `25f7d101d6d78501a635441addccde2ce7652b75` |

原错误明确要求拒绝该事件、对新的精确 base 重新资格。程序在 base 身份比较处 exit 1，未执行后面的 source／merge-tree 比较；第 5 步起的合并构造及该 lane native 检查均 skipped。记录支持 base 漂移，不支持 native 测试失败或代码冲突的诊断。

独立审查实际下载并解读 [artifact 17497809776](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50944025590/artifacts/17497809776)：ZIP 为 373 bytes，SHA-256 `18524e919dad23cedbfb13c548cea18ab1ead5e3c43707428cf4614d9f583bd0`，唯一成员为 `prospective-merge-identity.txt`，类型 `diagnostic_only`。其中两个父提交另与 Git 对象核对一致。此 artifact 属诊断证据，不能作为测试通过记录。

## 后续恢复

先核对新 main `fb2dadf20d79ed579c9047da993c1f9ab5f3519e` 是初始基线 `95db28a…` 的后代；目标 `topology_canary.rs` 仍为原 blob `b7f02f34ff58006ba4e73afcf400c1cb27ed0d4e`，新增测试路径不存在。原修复分支仅修改这两个文件，因此可以保留 main 全部增量并应用原两文件。

已普通推送双亲提交 `bec173c5d5378d00ac06a0056fe4a3243c19b981`，有序父提交为 `f20712c…` 与 `fb2dadf…`，tree 为 `894812ee62b5fe150f7deca038f61a5ea69e51a9`。GitHub 回读确认相对 `fb2dadf…` 只有实现文件和专用测试文件两处差异，详见 [CANARY_MAIN_REFRESH.json](CANARY_MAIN_REFRESH.json)。这是修复分支同步，不是合并 PR 到 main，也没有修改任何资格检查。

新 synchronize 事件触发架构 run `50945939429`、blocking run `50945939349` 和 V8 run `50945939432`；首次查询分别为 pending、pending、queued。后续必须用新 source、事件实际 base、prospective merge 两父和实际测试记录判断状态。旧事件固定原 base，单纯 rerun 无法替代新候选资格。

原逻辑提交 `0207011…` 的两条 lane 在目标 native 第 19 步已经 success，随后第 21 步 cancelled，required 聚合最终 failure；已完成的局部成功与完整 CI 未通过均保留。格式检查在 Pocket4 完整 checkout 上真实通过；后续同步保持两个源文件字节不变，但它本身不代替新候选的 native、lint 或完整 CI。
