# 观察时点研究与已有 Rust 实现的对照

这份补充只读核对既有实际结果，没有调用新的 Rust 测试。

生产分支已发布的 [riccati_graph_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6/codex-rs/hepta-ndu/src/riccati_graph_tests.rs) 含 `information_timing_reverses_root_choice`。其 early 图在 clock=1 观察分支，再等待7个单位；late 图直接持续8个单位。两者 terminal 净值分布为 -1/-3 各半，另有确定终值 -31/16 的对照动作。原求解器在两个图中得到不同的严格最优动作。

本次已接受的343项正常门在实际 stderr 中保留如下独立测试条目：

```text
        PASS [   0.008s] (225/343) codex-hepta-ndu riccati_graph::tests::information_timing_reverses_root_choice
```

该正常门原件为 blob 617a61e46f8e1d6b1364189344e5ff23423ed6e4，1,442,246 B，SHA256 f308ef435ee09f5cb06e61bcdb13f5641321d467e6d6bcc91edc58c28fb6d071。完整日志成员 `actual/test/stderr.txt` 为59,518 B，SHA256 843fdbac456bd081f294c2cd900976e27d25b806e77d8f8b0e98159fc47e971a。Root已核其原始H分页、343唯一通过条目和完整EOF；可见 [正常门发布记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76a92f880fa5f6d244dfe46466e39b239bf4a7aa/research/ndu_completion_20261219/recursive_control_20261222/account_hia_normal_343_v2/README_ZH.md)。

当前 RiccatiGraphV1 合同明确每条服务在完成前没有新信息，并要求随机完成、survival、reset 和约束使用显式有效状态。其信息合同digest是调用方声明，不自行证明真实环境具备相同filtration。

新增观察时点证明补齐严格等号条件、条件均值方差对应的误差双边界和一个两单位许可配置；它支持已有事件合同，不将现存正确行为写成新修复。新的有限数学参考也不计入343项Rust通过数，不替代自然事件生产器、偏好估计器、四模态解码器或真实奖励校准。
