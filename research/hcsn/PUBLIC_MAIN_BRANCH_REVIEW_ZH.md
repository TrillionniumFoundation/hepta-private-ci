# 固定 main 的 HCSN 分支差量与加法整合

比较基线：`b648eab6a6f50d3cd557733480c1595c17cb6bdb`。本文件仅使用公有 `TrillionniumFoundation/hepta-private-ci` 的材料。

**Newton 加法整合已完成。** 原固定基线缺失的 42 文件模块已发布至 main 的 [`e59b9a5136c8457a6e7921e7e71d66b0e57579d4`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e59b9a5136c8457a6e7921e7e71d66b0e57579d4)。主代理发布前针对当时 main 重新核对 12/12 原依赖，发布后回读 42/42 原 blob。本文下列路径数量及 273 分支统计仍以原固定基线为准，保留历史审计含义，不表示这 42 个文件在发布后仍然缺失。

本审计另行查询来源 head 相对发布提交的 ancestry：仍为 `diverged`，ahead 1 / behind 427。所选模块已按文件加法整合，整条来源分支没有被合并；原固定基线的 ahead 1 / behind 359 统计没有被回写。证据见 `NEWTON_PUBLICATION_STATUS.json`。

273 个已选 HCSN/FBSDE/rollover 命名 head refs 均已取得完整路径树并与固定 main 的 41,008 个 blob 路径比较。GitHub ancestry compare 全部成功、全部 diverged；247 份 API 文件列表达到 300 项上限，现已用独立完整树比较补齐路径差量。这里只完成全路径与 blob 身份覆盖，未声称所有分支内容、证明和实验均已经重新审阅。

## 四项具体差量

| 分支 | head | ahead / behind | 固定基线不含的相关路径 | 研究定位与本轮审阅状态 |
|---|---|---:|---:|---|
| `feature/hcsn-newton-completion-20261231-ed6d` | `8d1dd4dbd400b7e1bb4f6c20127d0a36065eca91` | 1 / 359 | 42 | 固定原 rate/Fano 目标的实际两点严格求解和 F64/F32 参数生成。42 个 blob 与源 commit 全匹配；12/12 原依赖在 main 同路径同 blob；原 31 项保存证据检查经明确迁址后本轮再次全部通过。已在上述发布提交完成完整模块的加法整合；原来源分支仍分歧。 |
| `codex/hcsn-resolvent-fbd3-20261230` | `88302c8958ae0e12526097e0062ae1b02782a387` | 1 / 1,628 | 4 | 同一 He–Xiong 金融模型、同一边界的 semigroup–resolvent 替代表达。原文有独立 Green/高精度和 Jacobian 核查，也披露局部速度有快有慢。本轮完整阅读理论，未重跑源码资格；适合先作为交叉验证来源，不替换冻结生产核。 |
| `codex/hcsn-theta-projection-fbd3-20261230` | `0d5dda91e10167520ae21d84f34dc46f37ada9e7` | 1 / 1,628 | 8 | 正指数记忆核、非均匀谱节点与有限全时间误差包络。改变谱参数后旧 state 不能按索引复用，需要历史重建、迁移或重置。不是新的停止求解器或完整模型质量证据。本轮阅读接口/理论范围，未独立重跑数值资格。 |
| `codex/hcsn-time-flow-fbd3-20261230` | `7fb7f9fa399dca21734f4b0fd6102dafd871c65f` | 1 / 1,628 | 9 | 仿射时变 CTMC 的时间冻结误差、选步及完整概率区间；原文区分严格包络和浮点诊断，保留首次参考比较失败。本轮阅读范围和原资格口径，未重跑完整 source/tests。 |

完整的新增路径与对应 blob 已列在 `PUBLIC_MAIN_SCOPE_MANIFEST.json` 的 `selected_new_only_paths`。这些分支同时包含与固定基线不同的既有路径。Newton 已只添加审阅过的完整模块，既有文件未回退；其余三个分支仍保持单独审阅状态。

## Newton 模块的完整性和边界

已将 `tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/` 的全部 42 个原始文件加法整合至上述发布提交，共 6,327,296 bytes；未覆盖任何 main 既有路径。该粒度保留执行前冻结协议、代码、科学结果、成本、资源终态、真实参数文件及独立验收，避免只摘取成功摘要。

本轮保存证据复核重新检查全部 22 份固定源/输入、516 个原事件、两组精确 Fraction 门、实际参数字节和原成本记录。只在内存中调整原审阅脚本的五个文件路径常量；原脚本字节、模型源码、门槛和输入全部保持。31/31 项再次通过，新增科学 solve/query/训练为 0。

原运行的结论仍只限一个冻结目标、原小域及两种具体存储编码：F64 和 F32 参数均被实际写入和读回，生产采用仍 false。历史 R11 预备成本和 R12 失败不属于新请求的 22.107 秒，也没有被抹去。保存证据验收通过不构成新的模型能力实验。

## 与当前各模块的关系

R18 处理 active/refractory 物理过程的 resolvent。离散二元停止和连续受控信念分别是其他模块。Newton completion 处理原物理目标下实际参数的生成和资格；它们有互补关系，但不共用一个“所有能力通过”的验收结论。

其余三个 12/30 分支分别提供金融核替代表达、记忆核近似和时变传播。名称都含 flow/resolvent 并不表示它们与 R18 是相同功能或可以删掉的副本。先在活动索引中明确模型与范围，再决定源代码整合。
