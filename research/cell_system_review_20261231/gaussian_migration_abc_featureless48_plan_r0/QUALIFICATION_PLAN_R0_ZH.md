# Gaussian 迁移 A/B1/B2/C1/C2：生产绑定与首个结构资格计划

## 冻结来源

本次新增代码只叠加于已发布的 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。完整候选仍为 `9711b0fbc30380b6f8dc9b376f9d19bfe15ae770`：48 个源文件、379,297 字节；其中 37 个为实际增量，15 个修改、22 个新增，11 个为逐字保留的已资格上下文。完整前像 26 份，全部与该生产提交的实际 path/mode/Git blob 相同；22 个新路径均不存在。这里没有用旧 pre-fmt/fix 字节替换已发布代码。

与已发布 19 源重叠的 8 文件中，6 个前像完全相同，2 个仅有实际格式变更。两次真实 `git merge-file --diff3` 均退出 0。所得 37 路径增量补丁仍逐字等于 `af887bb2d12fe7862a7e944b6b0d12cb0d39200c`，完整三方报告已保存。生产绑定新件为 `47460ef231e476fff3d0acda3862db6760e19cb5`。

## 这次可以检验什么

新增 27 个测试覆盖私有完整 lineage、E 的受控派生、同 cursor 的 Migration origin、原 source replay、原 File/witness 的持久 fence、完整单目标 genesis 的冷读以及 Unissued 拒写。它们仍是 authored、尚未编译或执行。

计划再执行原 combined19 的 25 个确切兼容性测试：4 source-pair、4 typed-prior 形状、2 prior-source、7 V1 Gaussian fence、8 原 Temporal parent-fence。这 25 个测试本次必须在新的同源测试产品上重新通过；其原历史结果不是这次的通过凭据。合计 52 个精确身份均只属于 `codex-hepta-neuron` 的 featureless lib。实际完整 inventory、ignored 和显式 filtered 数量必须来自本次 nextest listing，不沿用原 584/25/558/1。

## 执行计划与资源

计划复用已执行 combined19 的原控制提交 `d3f17b4a03eb79c8ffc941de5a966a2646ec14ac`，完整协议 Git `c26fa68299a27bb563b53f6fd0e0b767c5bb3e6e`。原 prepare、launch、qualifier、source guard 和工作流已经全文读取。新控制仍需另行冻结并交根审阅；当前计划不可派发。

保留原 13 命令顺序：4 个版本检查；初次 `just fmt`；完整 locked/offline metadata；scoped `just fix`；末次 `just fmt`；fmt-check；scoped Clippy；普通 Neuron lib build；实际 nextest listing；原 `just test`。不使用 cargo test、不启用 hia-native、不新增 worker 二进制或原生计算。精确 argv 和逐命令时间界在计划 JSON。

资源沿原 Ubuntu 24.04 / Rust 1.96.0 / just 1.58.0 / nextest 0.9.143 / DotSlash 0.5.9：2 CPU、12 GiB、7185 秒内部触发、7200 秒 service、7240 秒外层；初始空闲 60 GiB、剩余空闲 8 GiB、target 45 GiB、Cargo home 6 GiB。retry 为 0。准备阶段仍须核完整固定 Git 树容量，不能把先前工程投影当作此次完整 checkout。

只有 37 个增量文件允许在 fmt/fix 阶段变化。每阶段保存完整差分、全 48 源和完整工程清单；11 个已资格上下文、锁和其余源码保持逐字不变。真实构建前冻结末态，实际测试前保管完整测试 ELF；末尾核源码、工具、产品、JUnit、日志、原进程闭合及完整 artifact。失败保留原件，不自动重跑。

## 尚未关闭的生产边界

1. UnissuedGenesis 始终不能变成可写目标。本门的文件夹具能创建并冷读结构目标，不等于合法业务采用。
2. 原 source 的 lineage 来自完整 owner replay；公开数字 DTO、receipt 或非零 digest 不产生权限。
3. 尚无已接入的真实 selection issuer、可跨冷恢复核验的 clock-domain issuer，以及已资格的 native prior 返回来源。
4. B1/B2 的 HPTAGU01 仍绑定原 V1 source fence；C2 的 HPTAGF02/tag11 是独立 lineage fence，不能隐式转成 V1 或由它打开 target writer。
5. 本片保留同 scope、cursor、history 和观察时钟。下一不同任务的 fresh-seed 采用是后继入口，不由这次结构测试证明。
6. 当前代码已做文本父像/补丁/三方核对；Rust、fmt、Clippy、tests、native、model、dispatch、refs 均为 0。

## 交付与下一步

完整 48 源、26 前像、三方回执、27 源推导测试名和此前 A/B/C 原件均已有 Git 和私密 Library 保管。新生产绑定和 52 选择计划是独立增加的审阅材料，不修改既有候选。下一步是冻结可执行控制的具体增量及其完整依赖、容量和唯一执行身份；根审通过前不派发。
