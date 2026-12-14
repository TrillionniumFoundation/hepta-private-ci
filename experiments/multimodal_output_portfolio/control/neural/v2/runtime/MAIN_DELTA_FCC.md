# 主线增量复核：c88fb90 → fcc0dc0

2026-12-14 本轮继续执行期间，main 从 c88fb902634ee664a1598649d815648bb00eccfe 前进到 fcc0dc0884ac35ffb1685f84a2d038536606ffb8。GitHub compare 返回 ahead_by=12、behind_by=0，净变化仅两文件，共27行增加、22行删除。完整净diff与固定标识保留在 main_delta_fcc_inventory.json。

- codex-rs/hepta-control-plane/src/planner_store.rs：调用 active_len() 和 append_and_sync() 封装。复核范围是全部变化hunks。
- codex-rs/hepta-control-plane/src/planner_store_fs.rs：完整读取当前文件，Git blob c81041f37d5d052d0e86d97b84265e8c4b31e5e1。active 改为 Option<File>；替换前先校验 header，保留 writer lock，关闭旧 active handle，再进行既有同步发布并重开。发布或重开失败时 active 保持 None，相关长度/追加/恢复操作返回 Poisoned，避免继续使用已失效的 handle。

该提交标注为 Windows Planner replacement 修复。源码检查支持上述句柄与失败状态行为；本轮没有执行 Windows 或 Rust 测试，因此不将合并状态解释为跨平台执行已由本次重验。文件头仍明确 host 必须控制祖先目录，advisory writer lock 只协调合作写入者，不提供同 OS 凭据攻击者隔离；本次没有扩大该保证。

这49行未修改 NDU、Hepta 神经核、multimodal portfolio、训练器或 HIA 后端。故此前基于 c88 的研究边界不因该增量自动关闭。main 是并发活动分支，本页只覆盖这一固定 snapshot，不声称之后的提交也已审阅。

关联提交：https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fcc0dc0884ac35ffb1685f84a2d038536606ffb8
