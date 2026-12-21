# F32-02：递归层只清理本层拥有的集合项

## 结论与范围

本包基于固定提交 `9b849ab60cb26677831b3fcac409317093e9585e` 的 `codex-rs/hepta-evidence/src/qualification.rs`。生产前像 Git blob 为 `96a2e70141900db02cadfde08c208294d8618068`。只调整 `roles_have_distinct_authenticated_identities` 内部 `assign` 的 principal 插入分支：若本层没有插入新项，立即继续下一候选；只有已经插入的本层条目才能走到清理语句。

这是递归回溯状态的所有权维护。候选构造、角色顺序、principal 与 signing identity 的双重独立要求、调用方的 current-trust 过滤、真实性检查、过期判断、lineage、输入上界和返回类型均保持原字。没有修改密码学算法、签名实现、授权条件或持久化模式。

本包仅源码与元数据。没有运行 Rust、项目测试、数据库、H、模型、solver，也没有创建提交、更新分支或发起 PR。原有审计/研究包均未覆盖。最终编译及功能门仍由 ROOT 在精确目标前像上执行。

## 改动为什么足够

原实现将两个 `insert` 串在短路条件中，但循环尾部无条件 `remove(principal)`。集合的 `insert` 没有得到新项时，本层并不拥有该项。补丁将这一分支提前返回到候选循环，不再执行本层清理。

对一次 `assign` 调用，令进入时的集合为 P、K。维护以下不变式：

1. 开始检查每个候选时，P、K 与本层调用进入时相同。
2. 只有 `insert` 返回 true 的条目才归当前层所有。
3. 当前层返回 false 时，两集合与进入时逐项相同。
4. 返回 true 时，保留成功分支上的选择；外层只消费这个布尔结果并丢弃局部集合，原成功返回语义不变。

证明按剩余角色数归纳。无剩余角色时直接成功；缺少候选集合时直接失败且不写集合。一般层中：
- principal 已存在：插入未成功，直接 continue，两集合不变。
- principal 新插入、signing identity 已存在：仅 principal 属于当前层，尾部只删除它，恢复进入状态。
- 两项均新插入且子调用失败：归纳假设保证子调用已恢复其进入状态；本层依次删除自己插入的 signing identity 和 principal，恢复 P、K。
- 子调用成功：保持原来的立即成功返回。

由此，后续普通候选评估不会继承另一个失败分支的临时条目，也不会清理祖先拥有的条目。该证明只说明当前有限回溯函数的集合恢复与原独立条件，不是对整个证据系统的安全证明。

## 已读调用边界

`qualification.rs` 已全文静态读到末尾；受改函数位于原 1235–1289 行。调用方 `verify_chain` 先核 candidate、角色唯一性和上界，读取并验证历史行，过滤撤销/修正/过期记录，核对当前信任绑定及独立 decision 的 evidence-set 关系，再调用此函数。补丁没有挪动或删除这些步骤。

`lib.rs` 全文已读，现有 `qualification_tests.rs` 模块由原显式 `#[path]` 注册。测试文件此次只读了 1–365 行及名称索引；不声称全文审阅或新覆盖。三个既有 independence 用例分别涉及正常 distinct 身份成功、同 principal 不满足独立要求、不同 principal 但同 signing identity 不满足独立要求。这里只列原用例，未扩展或复现任何越权路径。

根 AGENTS 的相关要求保留：不新增测试专用生产接口；测试使用仓库 `just test` 入口；生产改动很小，因此不为这一个分支进行大文件抽取。

## 普通功能用例与验收安排

| 用例 | 预期 | 本包状态 |
|---|---|---|
| 原正常 distinct authenticated identities 的 qualification 用例 | 原 Supported 行为保持 | 既有源码已读，待 ROOT 原测试 |
| 原同 principal 和原同 signing identity 的独立性用例 | 原 Conflicting 行为保持 | 既有源码已读，待 ROOT 原测试 |
| 普通回溯中某候选没有取得 principal 新项 | 当前层没有清理权，继续检查下一候选 | 上述分支不变式静态证明 |
| 取得 principal 后未取得 signing identity，或子调用普通失败 | 只撤销当前层插入项，调用返回 false 时恢复输入集合 | 上述归纳证明 |
| 后续候选正常成功 | 成功分支返回 true；成功结果原语义保持 | 上述归纳证明 |

遵照 ROOT 的 source-only 最小维护范围，不新增测试专用可见性、shadow 实现或具体越权样例。新增功能回归代码数为 0；上述抽象分支证明不能冒称已执行测试，也不能代替 ROOT 的 crate 门。若 ROOT 要求直接可观测集合状态的单元测试，应另审是否值得提取既有私有 helper；本补丁不预先扩大 API。

建议 ROOT 按仓库既有路径在隔离目标前像上完成 `just fmt`、必要的 scoped fix 和 `just test -p codex-hepta-evidence`。本包只固定名称建议，未检查 ROOT 当前实际资源、就绪状态或运行任何命令。

## 集成与回滚

只有一个受改路径，完整前像、后像及统一 diff 都在包内。ROOT 需要先比较目标分支该路径与固定前像；若目标已不同，按小 hunk 审核整合，不能整文件覆盖其他变更。没有 SQL migration、格式版本或外部接口变化。代码回滚仅反向应用同一精确 hunk；不能把回滚等同于恢复有缺陷的所有权行为已经安全。

元数据检查仅验证固定原件的 SHA/Git identity、唯一替换、patch 正反向文本一致、受改区域外逐字不变、文件清单与写回后像。完整检查数和正常工具回执另存；这些数字不是 Rust 测试数量。未新增源码语义覆盖计数，B32 的 50 路径阅读仍属于原作者记录。
