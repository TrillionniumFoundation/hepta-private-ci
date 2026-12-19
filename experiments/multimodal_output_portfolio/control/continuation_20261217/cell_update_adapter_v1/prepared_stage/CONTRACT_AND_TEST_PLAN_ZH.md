# Controlled owner-fit：第一阶段合同与验证计划

## 身份与状态

研究基线 6da03ecd4a1cb331b45d001d4962c39b4e23fddb；最近旧父源重验头 890ffefae6da43444034ec6343c2900d4f4b3c74。
本候选没有 source commit/触发事件，仅 Git blobs，ROOT 单独发表。
core 7a89b0179653d05e581f4193f9e8e6635e10bc30（61行）；parent c094b64113e213e43a0281c718a1bace229b6d36（234行），仅原 ba9f09c6c5a6b16a460dd8121b98676b81263343 +3行。
integration fdcb973bd241531781930b8047509b380e9407c7（166行）。实际新增 Rust 230行。
当前未执行：AST/import/编译/测试/fmt/H 均0；不能继承旧 Bellman/owner 成功结果。

## 接口与边界

FrozenTerminalCellV1::fit_controlled_v2(self, &LedgerWriter, now, &WorkControlV1) 返回原 TabularOperatorArtifactV1。
它消费既有 freeze_terminal_cell_from_owner_v1 从真实 ledger records 产生的私有 plan，不收任意 samples、预训练 artifact 或 caller cost。
沿用的 receipt 重验不单独证明公有 receipt 结构原先由某次签名 Evaluator freeze 发出；完整 adapter 仍须保留真正 freeze 返回对象的来源。
旧 fit_terminal_cell_from_owner_v1 不变；新方法不发布、不自动选择、不更新 live weights。
关联方法属于既有公开类型，无需改 Bellman lib.rs；没有公开私有 plan/authority。

顺序：入口 control → freeze-clock → checked N+S×A 准入 → owner 重验 → checkpoint → 原 strict_controlled fit → owner 重验 → 最终 checkpoint → 返回。
最后检查在实际 artifact 构造之后。已知不足的操作预算在 owner traversal/fit 前拒绝。
原控制 source e5d070ea8162e98353961aa133636c5d965bbfdc；strict 9b14f10b9296a14e5a9fb8bde2e5ac69805f3abf；learner d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22。

成功计数含 N sample 与 S×A cell 迭代，不是 CPU 指令/排序比较/所有 owner 校验的操作数。
max_operations 是单次调用上限，不是多个调用累计 debit；clone/reuse control 不刷新 deadline，但也不累计计数。
取消/deadline 为合作式检查，不能中断正在进行的排序、owner 校验或哈希。硬墙钟/CPU/RSS 限制未在此建立。
now 是证据时钟参数，不是 elapsed timer；固定测试时间不等于生产 fresh native clock。
失败只返回原 Err，不返回 artifact/candidate；没有失败的实际 completed-count/elapsed/memory 回执，不能称失败成本已清账。
Generation 沿用私有 plan 原值；active dataset 重验不等于 CellUpdateCapability/frontier、Memory Replay 当前权限或后续发布代数已核。
没有 measured elapsed/peak-memory receipt、没有 memory=0 fallback；本阶段仅关闭私有 owner plan 缺受控 fit 入口，完整 B1 仍 open。

## 必要 integration 计划

真实 fixture ca00208afec224039dc1d0c7ce18024ca63c2db7（Agentd tests/support/terminal_cell_owner.rs）。
真实 revalidate/read/freeze 在 production.rs 9b45e099134fb06df367fd13eac87f06f26f4980 的591–657行。
fixture 的签名键仅 qualification，真实构造 durable ledger/witness/activated trust；不是生产新增 signer。

| 用例 | 必须观察的行为 |
|---|---|
| controlled_owner_fit_preserves_actual_artifact_and_ledger | 两个认证 episode 得到与旧入口全对象相同的实际 artifact；snapshot 不变；实际 read/abstain 预测为1/0，DENY_ALL |
| controlled_owner_fit_rejects_short_budget_and_cancelled_control | 两样本＋两cells在3-unit时拒绝；已取消4-unit control拒绝；snapshot不变 |
| controlled_owner_fit_rejects_changed_owner_evidence_and_old_time | 早于freeze的49拒绝；原Observer签署correction后旧cut失效，返回原Ledger binding错误，不追加记录 |

必须收全真实JUnit/日志以及3项非跳过结果，不能凭workflow success推验收。
测试不靠sleep，不修改进程环境，不验证固定常量本身，不运行旧科学。
ROOT后续对真实受影响crate使用既有just test，再scoped just fix、just fmt，保留真实returncode/patch。
遵守AGENTS：不在fix/fmt之后重测并称为同一原source测试证据。
无Cargo/lock/Bazel依赖变动；tests/*.rs由既有macro发现，tests/** compile_data覆盖同目录fixture。
Agentd无pretty_assertions dev dependency；本块沿已有owner integration的assert_eq，不为偏好新增依赖。

## 仍需的最小后续接口

1. 明确working bytes口径，给完整训练生命周期的真实观测或可证明内部上界。现V1没有指定必须RSS，也不能自行缩为单Vec容量。
2. owner验证实际Cell base/weights/generation，建立参数mask到真实字节的映射并判定真正changed parameters。
3. 使用真实dataset/records，固定dataset bytes/frontier/credit定义与身份。
4. 同步owner内执行真正fit；Memory await在锁外；返回私有candidate前再核当前source/relation。
5. owner产生update-binding，受检publication要求受签lineage，semantic artifact与payload hash分开。
上述缺口不能用caller预训练artifact/hash/cost填补。现有真实learner/source关系/publish/load/use均保留。
普通digest不是签名、授权、统计界或自然任务收益；新方法也没有宣称NDU全局最优。
