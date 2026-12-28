# 原整数 count 的 Riccati 包围

日期：2026-12-22（America/New_York）。

新 counted-law 数值profile保留原整数count：最多16,384个声明样本和1,024个正质量结果。
先精确加权求和，再向外包围均值至Q32，最后调用原纯flow；没有有限槽概率压缩，没有world mask替换。
完整定义、118/84位整数界及服务/DAG误差证明见 PROOF_ZH.md。

首次固定数学入口18场景全部符合预期：9有效、9拒绝，137新语义检查和6,229复用核guard通过。
Root独立128阶指数、替代Mobius公式和带符号floor/ceil复核422项通过，未重跑原入口。

| 固定数学场景 | 声明mass / atom | 实际区间raw宽度 |
| --- | --- | --- |
| 65个等质量结果 | 65 / 65 | 2 |
| 样本数上限 | 16,384 / 2 | 1 |
| 支持及样本数上限 | 16,384 / 1,024 | 1 |
| 近零fractional mean | 16,384 / 2 | 3，返回[-3,0] |
| -4与0 fixed point | 16,384 / 1 | 0 |
| 非point后继 | 23 / 3 | 612,926,042，保留原不确定性 |

这些是声明数学场景，没有新模型样本。单服务point后继已证明最多4个raw tick；
全图、统计、抽象和非point后继误差须继续传播。保留count消除压缩偏差，不消除总体采样误差。
原sum可等于2^48，所以最大49位计数正常；复用核119位最大值来自原mass<=64对照，新中间调用均通过118/84界。
4次exp、12次meanFlow属于新固定输入上的纯算术调用；0原suite入口、0H/Rust/模型/云/训练。

数学source：ca238325a46c3df6457c9b74d6578c87b802a4ce（384584B/77020c8293e968ba4e405c378f25a993f8d7c6af0be31af8ac7e834e8fc392ae）。
数学actual：9d8465a42a67dfa3e24da0143c5d0fb61dc5744c（447976B/94143210338c84714554eb411c38662dd50b6a31fe0d6ec3b4b9ef44d9bf331e）。
原RESULT：55635B/66cc1533e1de490c03ffcacef90dbf9d6fc2b72b7c80ab5316d1204ece41fde9。缓存121毫秒是原观察，不是性能结论。

Rust四文件候选 f1190f23785cfcee04a8073c855fcb9634c66ab5（97845B/d76129f2809e8b9834bc70f57c94ef0519fe51ff75f30195c56b5bf07df44fcf）
含240行实现、233行/8个回归及薄接线。原核、旧tests和依赖保持，移除registration即恢复原父文件。
候选还核原sample_count等于全部count之和，拒绝缺失质量、重复atom/evidence及clock/cost不符。
同伴全文静态审未见确定阻断；实际Rust编译、测试、fix、fmt尚待正常门。
Bazel锁刷新按上层 BUILD_GATE_APPLICABILITY_20261222.md 的依赖变更条件执行，原合同字节保留。
