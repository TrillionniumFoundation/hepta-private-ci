# 全局递归 NDU 的生成器梯度原语

本目录承接 [已存在的完整生成器梯度推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md)，新增可运行的固定正 eta 有限支持实现、独立高精度核验，以及动作误差与 Emit 估值的接线条件。

| 文件 | 内容 |
|---|---|
| `risk_kernel.py` | 稳定 CE、payoff 与 event-logit 两条导数、prior 导数、五通道 node VJP、精确 TV 模数 |
| `verify_derivatives.py` | 65 位 Decimal 参照、共享参数两层树、共享 successor 聚合、概率遗漏及 Emit 混填反例 |
| `verification.json` | 本次实际本地 CPU 核验结果、种子、环境与源码摘要 |
| `verification_initial.json` | 父级数值审查发现下溢问题前的原始记录；旧摘要不代表修复后的源文件 |
| `THEORY_ZH.md` | 模型条件、证明、数值接口、动作区间、一步与全轨迹改进的区别 |

## 使用

```python
from risk_kernel import entropic_backup

result = entropic_backup(payoffs=[-1.0, 1.0], event_logits=[0.0, 0.0], eta=1.0)
# 将这两条 cotangent 分别交给实际 payoff 路径与 token-logit 路径。
payoff_gradient = result.payoff_cotangent
event_logit_gradient = result.logit_cotangent
```

真实模型应将固定离散标签下的连续路径、标签概率、费用、时长、prior 和 encoder 初态的导数按同一冻结 profile 组合。`recursive_node` 提供 reward/continuation/discount/event logits/prior logits 五类 cotangent；支持不同事件数时可逐动作组合两个底层函数。固定 eta 与温度，不自动对预算菜单或停止事件求导。

```bash
python experiments/multimodal_output_portfolio/recursive_training_20261224/verify_derivatives.py --output experiments/multimodal_output_portfolio/recursive_training_20261224/verification.json
```

依赖 Python 3 和 NumPy。本次验证环境为 Python 3.12.16、NumPy 2.3.5，CPU。运行不访问网络、不申请云资源，也不生成音视频。

## 结果范围

144 个高精度标量场景、五通道 node 差分、24 个共享参数树的 120 个参数坐标、1,000 对 TV 分布及 20 个精确端点构造通过。六个正中间量/结果下溢反例均明确拒绝。遗漏 event-law 梯度的控制检查显示显著错误，避免只验证 frozen continuation 导数。

这些原语使 T1 的正风险梯度接口可执行。尚需真实 encoder/body/decoder 共同训练、独立任务评价、实际输出与资源计量，才能关闭完整 T1 和质量成本优势。当前没有训练自然四模态模型，没有建立总体误差界，没有赋予 production dispatch 或 adoption 权限。保持源结果里的这三个边界，不能把导数测试改记为训练收益。
