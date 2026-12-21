# CellPopulation runner 选择性集成：执行前合同

## 固定来源与目的

研究基线：`af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225`。来源 main：`dd25ea192c1be82044066706d38d894f74865ee6`。
目的：将现成 CellPopulationRunV1/staged 消费者接入现有研究 crate，验证其与研究学习实现共存、可编译，并通过真实 owner/journal 执行及恢复。
本切片仍使用 Sparse V1；不据此关闭第二 kernel、连续时间状态或 HIA 产品派发，也不声称新的学习收益。
本合同在修改隔离源码及运行测试之前生成。

## 预期文件范围

以下四个 Rust 文件完整取 main 固定 blob，预期不改变实现：

- `codex-rs/hepta-neuron/src/cell_population.rs`：`a1a10837c47ce5a7dcd9bbeffdcd35d5faeb8de6`，193 行。
- `codex-rs/hepta-neuron/src/cell_population_staged.rs`：`3a53ca07c61e3218626b5b0460f9d0cc8def4d85`，216 行。
- `codex-rs/hepta-neuron/src/cell_population_tests.rs`：`3362baee5a0c4e9ac743993146cc38d229654c61`，427 行。
- `codex-rs/hepta-neuron/src/cell_population_staged_tests.rs`：`bfe0f0f8c5c8265c62e58f80213db97eaa32d00d`，128 行。

另仅为研究 `codex-rs/hepta-neuron/src/lib.rs` 增加一个私有模块和五个显式导出：
`CellDeferredPreparationV1`、`CellDispatchTimingV1`、`CellPendingDispatchV1`、`CellPopulationRunV1`、`CellPreparedDispatchV1`。
该 lib 父 blob 为 `f0b6fcbee69546217b5d992f47588fdd366eded2`；交付具体插入，不覆盖 A4 并发导出。

只读依赖核查已确认：
- runner 直接调用现有 enter/infer/decide/commit/recover 与 owner/journal 接口。
- 基线 cell_owner/cell_inference/cell_types 与已审 main 的相关 blob 相同。
- main/base cell_test_support 仅有一处 Generation::new 参数注释差异；保留研究 helper，不复制覆盖。
- runner/staged 未调用 main-only Sparse state-split 辅助。
- 本次不添加 dependency、schema、unsafe、worker 权限或自动 Agentd 激活。
若编译发现其他真实不兼容，保留失败并报告；不扩散重构 sparse、training/store、A2/A3/A4。

## 真实验收范围

取 main 的六项 runner 和三项 staged 功能测试，不新造模型收益测试。
它们使用实际 CellPopulationRunV1、CellOwnerJournalV1、FileAnchorWitnessStore；
control fixture 计算真实固定 Q24 CellHead，保存并回读原请求 receipt，但不代表部署 host/Circuit 权限。

1. 旧 run 保持完整旧 definition 表，后继新 run 使用新表，输出实际不同的冻结 head。
2. reopen 拒绝 mixed/latest 表，原表重开后已完成请求不重新执行。
3. 不确定 dispatch 重开只读原 receipt，保留原成本，重复恢复不再执行。
4. 重复 cell 或跨 run/agent/principal 表在 journal 写入前拒绝。
5. source reset 保留版本，旧 source 在 dispatch 前拒绝。
6. 已过期 admission 不 dispatch，不虚构缺失 queue 测量。
7. staged 真实 owner 保留原 dispatch 时间样本，经重开/readback 完成原提交。
8. 丢弃 staged token 后 pending 保留；禁止 reset/新工作，未知成本不补零。
9. changed cohort/frontier 或过期 staged dispatch 被拒绝。

计划用原仓 `just test --locked -p codex-hepta-neuron` 入口覆盖受影响包：
先用九项相关测试定位接口问题；若通过且全包尚未验证，则执行一次 scoped 全包测试以检验研究学习模块共存。
实际采用的完整参数、Rust/tooling 版本、workspace/依赖来源、stdout/stderr、exit code、耗时与源清单都保留。
不调用 cargo test 绕过 just；任何环境失败均作为失败前缀保留。
不启动新的研究训练、native qualification 或 benchmark；既有包内学习 fixture 只作为功能回归。

## 隔离、source identity 与最终组合 gate

使用新隔离 ROG checkout/fixture，不改正在使用的 A4 或已封存研究目录，不更新 Git ref。
来源取固定 Git blobs；若采用缩减 workspace fixture，完整记录其原仓内容闭包与 workspace/锁文件差异，不能称其为完整 monorepo 构建。
执行前后记录全部实际编译输入和四个导入文件的字节身份；测试必须对应所报告源码。
lib 的并发合并由 root 完成；本代理的隔离通过不等同于 A4+runner 最终组合通过。
root 已保留最终组合的单次集成检查、`just fix -p codex-hepta-neuron` 与 `just fmt`；
按 AGENTS 保留 fix/fmt 的修改记录，完成后不无目的重复测试。

## 小提交安排

完整导入约 960 行，应拆成可审查的连贯阶段：
- 第一阶段保留 basic runner 与六项 core 测试，暂不声明 staged 子模块，加入 basic runner 导出。
- 第二阶段加入 staged 实现及三项 staged 测试，并恢复 main 原始模块声明和相应导出。
两个阶段的最终合并应回到上述四个固定 main blob；不因拆提交改动算法或现有 owner。
测试结果先对应完整隔离候选；中间提交若未单独测试则明确不称独立通过。

## 当前执行状态

本合同生成时尚未修改或测试候选。ROG 只读环境探测已取得 job id，
但 launch 返回 unknown；将按原 job reconcile 状态，不重新创建同一请求来猜执行结果。
该基础设施事件与产品测试失败分开记录。
