# HCSN 数值资格复验

固定主仓 [32528c1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5)。从 cd7b07de 起的 11 个提交改变 69 个 Git 对象，共 1,379,014 字节。另取 40 个 CPU 数值模块相关对象，在隔离目录用上游 run_cpu.py 原样重跑。两份清单有交集，不能求和作为唯一文件数。

| 复验对象 | 所见结果 | 适用边界 |
|---|---|---|
| Torch 长时钟 | 4 条测试通过 | Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0、Torch 2.9.1+cpu |
| HX renewal、readout、opposed | 三个入口均返回成功，内部检查全通过 | 没有消除反例或证明跨任务收益 |
| θ memory | 42/42 | 上游 v5 将负对照改成固定的 K=[1,−7]，需区分原先 v4 的失败 |
| 正谱解析目标 | 37/37 | 已给定密度和目标函数，未推到未知目标 |
| 上游自动测试 | 两个新运行在本次查询时仍在队列中 | 这次独立 CPU 重放不代表 GitHub 成功 |

原工作流 [52471737049](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52471737049) 的 θ 记录为 39/42。更换负对照前后的通过率不作能力升幅。新运行见 [52479358365](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52479358365) 和 [52480307703](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52480307703)。[队列记录](ACTIONS.json) 只保存查询时服务器给出的公开字段。

[首轮 CPU 记录](CPU_a.json) 保存 17 件输出的 SHA-256、摘要、独立运行器源摘要及 18 件内部依赖摘要。分发包不含这些原始运行时文件。源码只读检查在计算前后各一次，40 份均未变动。复核器检查源对象、摘要引用、章节和计数，不能用摘要恢复所有日志。请从指定提交重跑，耗时和带时间的输出摘要允许不同。

```sh
python -B tools/hcsn/main_delta11_20261229/check.py "$SNAPSHOT"
cd "$SNAPSHOT"
python -B tools/hcsn/qualification_20261229/run_cpu.py --output "$NEW_RESULT"
```

检查依据见 [SOURCES.json](SOURCES.json) 和 [VERIFIED.json](VERIFIED.json)。此提交的 Temporal V2 把投影和时钟状态分开。HIA 与真实 Rust 的比对单列，未将无损回放作为环境奖励或独立采用。
