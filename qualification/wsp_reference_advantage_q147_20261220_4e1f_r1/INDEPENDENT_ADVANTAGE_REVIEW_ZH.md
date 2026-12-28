# NDU 参考优势诊断：独立只读审阅

本审阅检查原诊断的数学论证、到达性实现与冻结结果；没有重跑 Actor、优化器、策略价值递推或生成新候选。数值计数来自该诊断的 RESULT.json，并非第二次独立实验。

## 审阅结论

有限 DAG 上的安全动作条件成立：若所有实际选择满足 Q_ref(s,a) >= V_ref(s)，且转移概率非负、沿用相同支付和原规范化 law，则逆序归纳得到所有状态的 V_new >= V_ref。若安全集合中的全部优势都是零，V_ref 对每个该类策略满足同一 Bellman 方程，唯一性给出完全相等。当前输入不属于这种零机会情况。

共同组安全集对每个相同 hidden/mask 的成员、两个 law 取交集。原诊断逐组核对保存的安全集与 reference witness；共同安全动作不自动保证可由 Q147/Belief49 的共享权重和原预算实现。

根严格改进采用第一次进入目标组的见证。只改这一组时，首次进入之前的原 reference 路径保持，进入时的严格优势不会被随后安全策略抵消。实现遇到该组即停止沿 reference 继续遍历，避免把较晚出现的同组状态误作未受干预的见证。

安全动作边并集放松了全局共享策略的一致性，因此可达性只提供上界。原诊断同时保留 reference 正概率可达、结构可达和并集可达；零概率边不能成为正概率见证。输入全部 66 个 law 的终止质量精确等于 1。

## 结果含义

- 8202 个组中，2003 个存在共同严格动作，共 3220 个组动作。
- 114 个组动作有首次进入根见证，涉及 20 个世界和 40 个 world-law。
- R3 保存的动作与完整价值仍逐项等于 reference。因此此前零增量不能解释成公共安全集合已没有优势；它与 R3 未改变实际动作一致。
- 下一步要核实这些抽象动作能否由权重兑现，随后验算原 Actor 和所有状态价值；本审阅本身没有提供权重候选、最优性或新泛化收益。

## 审阅输入身份

- RESULT.json: 52207 bytes, SHA-256 2061537bda43212def2d1a512dcd636aab76a7d53a2e21acfb15c9d97b24ef39
- PROOF_AND_SCOPE_ZH.md: 2429 bytes, SHA-256 10d3f0779fe4f40ada74cccf3892e266905377868cff2ded239ef87deee07af3
- diagnose_reference_advantage.py: 22652 bytes, SHA-256 570f77e389c6cec5d8c087de4d7e5b520ca1fdee84685724761b5a39a72cd748
- frozen_value_core.py: 4912 bytes, SHA-256 b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314
- PROTOCOL.json: 2378 bytes, SHA-256 d0a7c65012d9e2c0d49db7bf22db953cc8594ca12f5b742a41504c735d96676d
- INPUT_MANIFEST.json: 39256 bytes, SHA-256 4313268d3aec1ae18f5f2ccbee0dbc76a3fde67773612c9527e2249886762c1a
- SOURCE_FREEZE.json: 1008 bytes, SHA-256 97b7ce5d10c2eeb80756fe00b9d36a6501831964283243953e5c14d18b765341

审阅仅覆盖这组既有设计世界的固定 law/支付与读出参数族。它没有改写产品 NDU 定义，也没有把该组计数解释为 pocket4 Laya 的新能力。
