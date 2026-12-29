# HCSN 双状态事件内核接入 Rust Cell 日志

在 [5f46a2a2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5f46a2a299ed65a2cdb72d7f7a93138929f0e158) 的 hepta-neuron、hepta-types 和 hepta-infer-core 三个包上锁定 237 个文件。只增加一个显式可选内核和测试入口。源与安装边界见 [stage.py](../../tools/hcsn/typed_renewal_20261229/stage.py)。主线和生产配置未改动。

| 离线单线程验证 | 通过 | 失败 | 验证范围 |
|---|---:|---:|---|
| [固定基线](BASE.log) | 368 | 0 | 三个包组成的隔离工作区，运行 hepta-neuron 全部测试目标 |
| [新内核](PATCH.log) | 373 | 0 | 既有测试项全部保留，新增 5 项 |

采用 Rust 1.96.0、单编译线程、独立空目标目录及相同 24 依赖离线锁。只保留三个包所需的工作区声明，未跑整个上游工作区 CI。构建加测试分别耗时约 27.46、27.92 秒，不用来认证时延。[回执哈希](RUN.json)对标准错误只保留摘要。

## 接通范围

- 走原有 prepare、infer、decide、commit 和文件见证日志。17 种角色绑定各提交三次、重开、读取快照，再提交一次并重开。第四次请求消费重开后第一坐标的投影。重开自身不调用模型。
- 另做 31 个事件的两条同输入路径。逐事件重开的一侧与不中断的一侧在决策回执、完整快照及后继编码上相同。这里的重开是同一测试进程内关闭文件后重新打开。
- TemporalTrace 用相同外部 schema 和参数身份打开新日志被拒，旧字节保留。覆盖时钟重复、状态单比特改变、摘要重算后仍越界、驱动越界和 Sparse 降级。
- 真实文件日志和 Rust owner 沿用原实现。推理端口用上游 RecordedModel 测试替身，返回有界驱动及零预测。未覆盖生产 Agentd 真实提供方调用及采用。

## 状态和数值合同

闭式连续动力学取两种事件时长 0.91 和 0.135。一次合规事件各推进一次。墙钟只约束单调性并进入状态身份，长间隔不自动模拟多次跳转。每个驱动有两种极性与两种时长，每个组合保留边界 b 和就绪度 u，共八个 Q30 字。初值均为 1/2。每个状态字 4 字节，权威检查点的有界字节计数为 248+32×width。Q24 投影只用于读出，后继继续使用八个完整 Q30 值。

权重由 [emit.py](../../tools/hcsn/typed_renewal_20261229/emit.py) 以十进制 72 位与 112 位分别生成，两次最近偶数取整后完全相同。每个时钟 257 行，每行五个系数，实际 2,570 个 u32 共 10,280 字节。驱动 Q24 区间 [−8,8] 线性映射到 [−0.4,0.4]，在相邻两行间用 20 位整数插值。此小内核验证与三档同源的连续更新律，未在日志内运行整份大模型。没有 GPU 或参数拟合。

取 S=2³⁰。更新分子为 w₀b+w₁u+w₂S 及 w₃u+w₄S，各加 S/2 后向下整除 S。生成与单元测试共同核对每行三项和、两项和至多 S−3。非负凸组合保留此界，每个系数插值最多上舍 1/2 单位，故两组和均不超过 S。旧状态在 [0,S] 时分子不超过 S²，加半单位后仍适合 u64，舍入后仍在 [0,S]。投影为两路正负边界差求和乘三再除 128，向零取整。32,768 步互反测试同时核查范围与对称性。这是定点域不变性，不能证明与连续实数精确相同。

## 离线复现

准备锁定快照的三个包、Rust 1.96.0 和已缓存 Cargo.lock 所列依赖。SNAPSHOT 指向该快照根。下列命令在本分支根执行，两个输出目录须为新的路径。

```sh
p=tools/hcsn/typed_renewal_20261229
python3 -IBS "$p/emit.py" bank.rs
cmp bank.rs "$p/hcsn_weights.rs"
python3 -IBS "$p/stage.py" "$SNAPSHOT" kernel31_base --base
python3 -IBS "$p/stage.py" "$SNAPSHOT" kernel31_patch
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
for t in kernel31_base kernel31_patch
do
  (cd "$t" && CARGO_TARGET_DIR="$PWD/target" cargo test --offline --locked -p codex-hepta-neuron -- --test-threads=1)
done
```

每次重放均应保留原测试并额外通过三项日志和两项数值检查。重放时长与标准输出摘要依机器而不同。
