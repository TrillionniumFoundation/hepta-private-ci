# 实际随机 STOP 递归 NDU actor 资格

本目录把封存 e2058 的停止树公式接入原 Hepta 神经 actor、硬预算、真实 core/VERIFY/STOP 以及图像、声音、视频、文本交付。它是独立研究源，未改任何已完成学习研究、旧八端点结果或强确认协议。

## 冻结问题

在同一未更新祖先、生成器固定的条件下，实际动态行动/STOP 的有限递归 NDU 树目标，能否产生完整、正确的四块 actor 首阶梯度？整个受影响孩子基线的原生值是否保持一致，在全部三个固定输入、各 8 个树上方差如何？实际输出 law、完整 proper risk 和有限 J 到人口 W 的值区间能否保留完整证据？

本资格不以“方差下降”作为通过条件。全部 PRIMARY 向量都保留。本文和代码中的 population 值区间依赖明确 law 前提；原浮点核全域 totality 未解决。若目标是动态策略训练收益，需要在资格成功后另行冻结训练/强固定对照，不能据本资格先宣称已学会最优 portfolio。

## 完整人口

| 项目 | 预定数量 |
|---|---:|
| PRIMARY 输入 | mask 1、8、15 的三个固定原输入 |
| PRIMARY 树 | 每输入 8，共 24 |
| 主树 branching | 4、2、2，实际 STOP 即吸收 |
| 完整 actor 梯度 | 24×2=48；全部四 actor 块 |
| 同流原路径 parity | 3 个 branching111 候选＋3 条原参考 |
| 强制 control | 最大 shared 树、立即 STOP，各 1；0 actor 梯度 |
| 总候选树 / encoder | 29 / 32 |
| 完整输出 / 媒体 | 122–410 / 488–1640 |
| 实际 core / actor draw | 28–718 / 102–690 |
| 实际研究 tariff | 8150–51590 credits |
| 参数更新 / 裁剪 | 0 / 0 |

实际 native 模型为原 CPU float64 单线程 profile。forward 仍有 59 个 requires_grad 块；仅请求四 actor 块、388103 参数的导数，全部模型/缓冲逐 case 哈希不变。没有优化器操作。

每个 active 节点在动作前固定 `c=1/16,beta=1`，随机 STOP 位于条件均值内部；停止后 identity、无未来收入。终端是实际全模态输出对完整条件 Q 的逆核值。有限目标 `J_(4,2,2)` 的人口值偏差统一界为 `1584923/362208000`，约 0.0043757；这个值界不推出人口梯度接近。

数值 actor 系数来自 native Q64 区间中点与 binary64 谐和递归的实现 `J64`。完整根外包检查其当次值误差，直接 logit 门检查该系数的真实接线；两者都不是 exact finite J 的统一梯度误差证书。人口值区间仍使用全 outward 端点。

## 执行接口

先完成源审查和 source seal，再另行得到科研执行授权。命令接口为：

```bash
python -B qualify.py \
  --source ORIGINAL_NUMERICAL_V5_SOURCE \
  --cv-source ORIGINAL_CV_V5_SOURCE \
  --actor-source ORIGINAL_401E_ACTOR_SOURCE \
  --ancestors ORIGINAL_ANCESTOR_DIRECTORY \
  --data ORIGINAL_3571_FILE_DATA \
  --actor-qualification COMPLETE_SAME_ENVIRONMENT_18_PATH_RESULT \
  --output NEW_NONEXISTENT_OUTPUT_DIRECTORY
```

输入源和原数据、模型全部逐 hash 准入；父 18 路径/6 actor 梯度资格的四件回执必须来自相同实际环境及相同科学源，包含真实零步 Adam 第二实例恢复。不能把 fenced unknown 历史当成功证据，也不能硬混用另一 Torch 版本回执。此门是 portable 的相同来源与实际环境检查，实际四回执哈希进入新 ADMISSION。

所有原参数、模块及 state clone/actor/logit/core/VERIFY/STOP/decoder/emission/codec 数据都执行原数值合同。parity 对全部实际动作和完整 tensor packets 做相同随机流比较。数据目标 API 保持原四条独立交付 guard；四条由不同首簇的固定 first-child 路径提供，且先完成全部真实叶。

## 输出与审查

`REGISTRATION.json` 记录 29 个完整 case、全部可能创新地址、原路径复用范围及精确偏差。`COMPONENTS_LOCAL.json` 为纯 Fraction 组件回执，0 神经调用。`COPIED_SOURCE.json` 记录复制源与 actor moments 的机械命名调整。

实际运行若获授权，将保留全 case、全部原生 packets、真实媒体、实际随机拓扑及预算、完整 target/kernel 区间、48 个完整 actor 梯度和所有直接 actor logit 偏导。三个汇总完整报告 raw/centered 的四块方差，不筛去负面结果。每输入只对 8 个新 PRIMARY 整根进行一次 Hoeffding+B 值读取；强制 control 和旧 parity 不纳入。

任何失败都保留完整已发行前缀、源 pin、实际操作、错误及模型/当前 state，立即停止；不自动重跑或换 seed。原模型数值拒绝保持原拒绝语义，不在本研究内暗换成另一个吸收 law。
