# ObjectiveStart 真实目标材料交接

## 可提交范围

7 个文件，新增 468 行、删除 4 行，共 472 行变更；生产源码与导出接线共 163 行。新增生产模块 129 行，独立测试模块 306 行。没有改动依赖、wire 格式、CLI 开关或默认 serving profile。

`ObjectiveRuntimeHost::submit` 在真实 AuthBus 验签、目标 admission/compile、RunStart WAL append/readback 和 current trust 复核之后构造借用型 `AgentdCanonicalObjectiveMaterialV1`。构造函数只对其父模块可见，字段私有，无反序列化入口。provider 获得实际 source envelope、宿主选定 profile、宿主 context 和 publication；它不能通过 wire 构造该材料。

真正调用 provider 前保留 `require_current_run_start`，再核对目标材料与实际 RunStart。provider 返回后，在原 invocation identity 校验和 owner 执行之前，完整比较它返回的三个 objective 输入。原有 generation/fence、半配置、Production host、startup authenticated retry、owner freshness 和 evaluator 规则保持。

本次没有生产 provider 实现，也没有制造其他 owner 的输入。新测试的观察型 provider 始终返回明确未就绪错误。该改动关闭的是目标材料传递缺口，不是完整七 owner composition、七种细胞职责、生产采用或 RSI。

Rust 内部 API 变化：`AgentdIntelligenceInvocationProviderV1::build` 增加借用型目标材料参数。冻结树全仓搜索未发现已有 trait 实现；新测试提供首个明确拒绝继续执行的观察实现。原私有 `AgentdIntelligenceInvocationV1::validate(identity, record)` 签名保留。

## 实际验证

环境：ai395，Rust 1.96.0、just 1.58.0，独立任务目录和 target。测试基线为冻结 26eb2d635916be55600fdd1c47cc4d07d24e2805 加此前交付的多头 worker 变更以及本片源码；不声称整个远端 PR 最新 head 已运行全 workspace 测试。

命令：`just test -p codex-hepta-agentd --lib --locked --test-threads 2`。默认 feature 的 Agentd library 共 269 项，269 通过，0 跳过，nextest 执行阶段 44.080 秒。

新增两项测试经过真实 control socket、签名验证、Fleet/SQLite fixture 和 RunStart WAL：

- 正确材料到达 provider，修改 source/profile/context、代次、fence 或签名序号不能替代材料；provider 返回未就绪后没有 run admission。
- 精确重试返回同一持久化记录、原 publication/chain 身份，WAL 字节不变；startup reconciliation 仍等待完整 authenticated handoff；未签改写、错误 spawn generation 和当前信任撤销不再次调用 provider。
- runner-only、provider-only 和无 host 的 Production 配置继续拒绝；既有显式 Development 兼容路径由原有测试覆盖。

首次编译因 3 个既有测试调用旧私有 `validate` 签名而失败，尚未执行测试。修复是保留原签名，把新的输入比较放在真实 state 调用位置；失败日志和原始 patch 完整保留。

`just fix -p codex-hepta-agentd --lib --locked`、`just fmt`、`git diff --check` 均通过。Clippy 另自动修改了本次范围之外的 `compaction_checkpoint_host.rs` 两处建议；已在本任务隔离 checkout 中恢复其精确已测试 baseline，并保存自动修复 diff 与恢复记录。7 个交付文件和此前 10 个 worker 文件的 SHA256 均与测试/已交付源码相同，最终 git status 没有额外路径。已有依赖与旧模块 warnings 留在日志，没有宣称零 warnings。未在 fix/fmt 后重复测试。

独立静审由 seven_cells_audit 完成：确认构造位于 publication/readback/current trust 之后、WAL mutex 在 await 前释放、类型不可由 wire 构造、guard 顺序保留、错误返回没有被当作成功。

## Git staging

已经创建 7 个 Git blob 与一个 **src 子树**，未创建 commit、未移动任何 ref。

- 子树路径：`codex-rs/hepta-agentd/src`
- 基础子树：`363a92b0c8d105f512dfd13bb30b4108ed9d4a3e`
- 新子树：`a5dc533313d349057084b3b0d3b22d038e9dccf1`
- 已核实远端分支 head `87091fdd85ed67a41c9b9e079a28f275e585623e` 的该基础子树仍与冻结树完全一致。

根提交应使用 root 当前分支的 root tree 为 base，并应用 `GIT_STAGING.json` 中的 `tree_element`；这里提供的是 src 子树，不是仓库 root tree。也可用 `TREE_ENTRIES.json` 中的 7 个完整路径 blob entries 在当前 root tree 上应用。

## 仍需单列的材料缺口

1. canonical neural stage 仍直接调用 `sparse_tick` 并未消费 `AgentdNeuronOwner` 的真实持久化执行结果；本片没有把 raw vector 或数值头命名成完整职责。
2. 通用 NDU、prompt、context 和 intuition 的生产材料装配仍缺失。现有控制面的实测 context 条数/字节 NDU 有自己的目标语义，不能替代用户 Objective 的通用效用。
3. evaluation use attestation 必须绑定实际 run/objective/snapshot/context/candidate set/selected candidate，由已激活的独立 evaluator trust 验证。provider 不能自签、填 fixture 或跳过该边界。
