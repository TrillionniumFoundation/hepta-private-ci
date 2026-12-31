# 七模块映射增量核查

本次按 hepta-private-ci 的 `31182cf7edf346edc69e7d24a798c2e5f8afc2a5` 核查，比原先的 `30b15bf` 前进 18 个提交。新增 Rust moment-history 接口保留每个动作—可见观察历史为独立状态，接入既有 finite-NDU 求解器返回完整两决策递归策略；共享组装/求解预算和取消，归档测试 130/130 通过，含 7 个新 history 测试。因此“仓内没有 Continuation/NDU 规划”已不准确。

但该适配器不调用 HCSN、encoder 或 decoder，不含隐藏状态 posterior；观察可见性、条件律校准和真实费用由 caller 证明，返回权限为 DENY_ALL。它不把 Laya 的某个权重矩阵变成 Belief 或 Continuation Q。PenDigits 仍是 z/a/b 表示、erfc 首达代理、初始值与连续补充式 reset、反向 drive 双通道、模板读出；动力学参数是程序常量，NDU 是外部分类标签目标。

新增 feature-summary transport 可在已证明 H_new=HT 时保留完整二次读出目标并直接 ridge 再解；若 GELU、循环演化或 reset 引起非线性变化，旧摘要缺少交叉统计，须由数据 owner 提供实际联合特征，不能假称权重低秩即激活低秩。最新进展减少了规划接口及统计复用缺口，未闭合真实模型语义绑定和生产 owner。

固定源码与说明：

- [Moment-history README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/research/ndu_portfolio_continuation_20261229/native_moment_history_adapter_v1/README.md)
- [Typed task and policy](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/codex-rs/hepta-bellman-operator/src/research_moment_history_types.rs)
- [Native history solve](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/codex-rs/hepta-bellman-operator/src/research_moment_graph.rs)
- [Feature transport contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/tools/parameter_field/FEATURE_TRANSPORT.md)
