# 控制器变更审阅索引
1. 来源是已实际使用的 v4 controller / v6 guard，不是重写 Rust 被测实现。
2. control_common 只指向新 ROOT/stages，原 META 和 OLD_CORE 单独常量；prepare 原子创建新根。
3. prerequisites 固定旧三 metadata/core 实际 H/result/全部流及旧两套锁；新 owned_prepare 另取新 H0，严格区分两代执行。
4. profile_sources 逐字等于 revision_03；readback_process 逐字等于已审 v4。冻结器再核原件 SHA。
5. profile_gate 保存父/有效环境、配置来源的0600原件与公共投影；物理 Cargo使用同一 overrides，结束后再核。
6. prepare 从固定原件复制，seed lock替换只发生在本次新副本中；不执行任何 metadata。
7. build_state_id 仍用原公开 Agentd crate、原features、-j2/885s；新增profile来源和完整源manifest收尾读回。
8. seal保留真实build H门，并绑定新key/result；readback还绑定本次真实seal H及receipt。
9. 原v4收尾deadline修复保留；seal加入25s内部门并记录费用，外层原30s不变。
10. 新ROOT的6GiB采样/8GiB最终门与历史失败约6.45GB分账；没有删除、移动或覆盖旧target。
11. 本包仅AST/源身份/逐字归档；未运行新的capture、复制、Cargo、Native或旧tests。是否符合运行预算仍未知。
12. 需要重点独审：新旧root路由、私有snapshot与actual overrides绑定、seed锁替换对象、真实H与最后deadline门。

## controller v2 的唯一来源修正
原 controller v1 prepare 已实际失败 PROFILE_SOURCE_ADMISSION；保留原execution根与结果，不重放。
新 BASE/ROOT/key 独立，profile_sources 逐字来自 profile revision_03；仅认可原634B Windows flags配置来源，其余准入条件不改。
control_common 的执行逻辑、prerequisites/prepare/build/seal/readback/profile_gate/readback_process 运行字节除明确路径常量外不改；精确差分另附。
原 metadata/core/锁与完整预算全部保留，失败原prepare不能作为新 owned_prepare。
为原 prepare 的 ROOT.mkdir 提供普通父目录：冻结器只可创建新的空 work-root 父目录，execution_v1 自身保持不存在；该事实单列 STATIC_REVIEW。
