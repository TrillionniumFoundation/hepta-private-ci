# GitHub HCSN 增量审计与架构选择复核

客户端日期：2026-12-27，America/New_York。全部结论固定到本目录记录的提交；连接可见范围为 41 个仓库。

## 覆盖更新

本次重新核对 41 个默认分支头，相对原 `audit/CURRENT_COVERAGE.json`，36 个相同、5 个变化。连接中的仓库集合及默认分支名没有变化。完整身份与 API compare 元数据见 [CONNECTED_DEFAULT_HEADS.json](CONNECTED_DEFAULT_HEADS.json)。这次更新是默认头和增量路径复核，不将原先读取过的文件自动标记为重新逐行审阅。

| 仓库 | 当前固定提交 | 增量覆盖 |
| --- | --- | --- |
| hepta-private-ci | `a09f6a410113eea200c5d4651d1c61d8dc7e0fea` | 43 个提交，262 个改变路径，均为 HCSN 范围 |
| hepta-papers | `161fd87fdc875414a018ad8f24cb0edddd85e25d` | 1 个提交，2 个 DQN 当前版本索引文件；本增量未改变 PFT 正文 |
| HeptaKernel | `5448fe1df773e4dd207cbe5fe89be7456bd28126` | 13 个提交，164 个改变路径，未见 HCSN 命名路径 |
| HeptaTorch | `fd7e45c4e9027432543dcaae8e99d73bbc0f97eb` | 70 个提交；完整树差异为 1,920 个叶路径：新增 1,909、修改 11、删除 0 |
| theta-theory | `b2fbed6da19347e9d8c5a75ea432aaddda602312` | 31 个提交；完整树差异为 471 个叶路径：新增 454、修改 17、删除 0 |

上述两个仓库最初的 compare 接口均返回 300 条，原始截断记录保留在 `CONNECTED_DEFAULT_HEADS.json`。随后按固定 Git tree 对象递归展开全部变化子树，对未变化子树按相同对象身份复用先前完整路径基线。实际展开 367 个子树对，按 Git tree 的对象字节编码独立重算并核对 418 个唯一树对象，未展开队列为空。HeptaTorch 当前文件对象数为 194,549，theta-theory 为 35,513；两者本增量均没有 HCSN 命名的变化路径。这个方法闭合了默认头增量路径列表的截断问题；文件名未命中并不证明其内容与 HCSN 无关。

完整接口证据保存在 [COMPLETE_CHANGED_TREE_METADATA.json.gz](COMPLETE_CHANGED_TREE_METADATA.json.gz)，全部变化叶路径与复用前缀保存在 [COMPLETE_CHANGED_TREE_VERIFICATION.json.gz](COMPLETE_CHANGED_TREE_VERIFICATION.json.gz)，可直接阅读的计数与内容身份见 [COMPLETE_CHANGED_TREE_SUMMARY.json](COMPLETE_CHANGED_TREE_SUMMARY.json)。校验器在 `python -O` 下运行成功，使用显式错误检查，源文件位置为 `tools/hcsn/direct_programmed_stem_20261227/r2/audit/verify_tree_delta.py`。复现命令从仓库根目录执行：

```bash
python -O tools/hcsn/direct_programmed_stem_20261227/r2/audit/verify_tree_delta.py \
  --metadata research/hcsn_direct_programmed_20261227/r2/audit_refresh/COMPLETE_CHANGED_TREE_METADATA.json.gz \
  --prior research/hcsn_direct_programmed_20261227/audit/CURRENT_COVERAGE.json \
  --output /tmp/hcsn_changed_tree_verification.json
```

该校验读取树元数据，不读取源码 blob，也不重跑这些仓库的实验。完整路径覆盖、源码语义审计和实际实验验证是三个不同范围。

主仓库本次 `git ls-remote --heads` 返回 5,934 个分支，其中 249 个名称含 HCSN。原先 248 个 HCSN 命名分支均保持原提交；新增的是本任务的 `research/hcsn-direct-programmed-20261227-7ccdb09f`。见 [PRIMARY_HCSN_BRANCH_HEADS.json](PRIMARY_HCSN_BRANCH_HEADS.json)。这仍然是命名与版本覆盖，不是 5,934 个分支的语义审计。

此前查明的 Hepta HIA/HCSN 分支仍固定于 `da1756d9ee9a7b60e6418c8b63ab43edc07a093d`；hepta-runtime SmallHCSN 分支仍为 `9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e`。默认分支未变化不能替代对非默认研究分支的检查；原审计中 SmallHCSN 大测试子树的覆盖限制继续保留。

## 读到的新结果如何影响选择

主仓库的新预算控制器实际安装了 324 个 float32 系数，组合参数为 1,762 个。其固定 16 场景结果：总成本均值由原紧凑控制器的 `0.1971743126788611` 降至 `0.168090669640927`；零动作均值为 `0.1689762863303112`。相对零动作的均值优势约 0.52%，但胜／负为 **4／12**，中位成本差为 **+0.03061184560198711**。四个胜例全是常量目标；反转、切换和斜坡场景均失败。

根审计重新计算了原始 16 个配对差的均值、中位数与胜负数，全部一致；三个原始来源的 Git blob 身份逐个验证通过。这是对保存结果的独立算术复核，未重跑原实验。来源及精确记录见 [LATEST_MAIN_RESULT_CROSSCHECK.json](LATEST_MAIN_RESULT_CROSSCHECK.json)，原文为 [固定 main 的预算控制结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md)。

该结果支持继续研究显式控制权重的任务价值，同时保留跨目标族稳健收益这个 blocker。R2 的已知两状态 belief／预算控制问题与该外部植物任务不同，不能用 R2 的成功把该失败关闭。

## 当前架构决定

共享执行主干继续继承原 `rsi_stem_20261227` 的输入条件化两状态 renewal 结构，并将可验证的任务语义放入明确模块：历史状态递推、typed 知识参数、预算与价值读出、代际发布和显式持久记忆。选择依据是已有完整 latent、多角色 ABI、流式状态和实际三档实现；没有同预算全架构族实验支持“全局最优”。

R2 已实际测试本任务的 100,807,692、503,654,412、996,651,532 参数稠密制品。当前语义头使用固定子空间，稠密残差经正交投影在精确算术中不影响该语义读出；全主体和通道消融的决策一致，FP32 误差反而使 Q24 坐标发生差异。因此在当前已验证任务上，紧凑语义算子是更经济的执行选择；三档稠密制品继续用于真实主体接入、编辑和规模消融，不能把存储规模计作新增知识。

已有三档完整权重并不等于已完成 foundation 能力。仍需以独立任务证明：新增可编辑模块带来收益、11 个角色共享同一表示有正迁移、长期记忆在跨任务下可用、语义前端能处理真实输入，以及主体容量扩大有可重复的质量收益。接口合规、hash 一致、回放成功和数值资格分别解决工程问题，不能代替这些质量证据。

## 已发现缺陷的处理原则

本轮 PFT 图场编辑器的独立审阅发现三个数值反例，详见 [数值状态纠正](../parameter_field/NUMERICAL_STATUS.md)。原始成功和失败记录一并保留。后续 v2 对实际物化后的二进制浮点权重用有理数精确计算信任域条件，并在本机和 Pocket4 完成回归；详细适用条件见 [v2 根审阅](../parameter_field/v2/ROOT_REVIEW_ZH.md)。这个修正独立于三档模型权重的 CPU 构造与已有正常尺度 provider 联动。
