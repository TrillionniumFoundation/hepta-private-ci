# Omni 固定 sampler：一次真实有限资格的保存结果

**这一次资格实际成功；其中预声明的广播异常、块外改写、未完成输出和故障注入均完整保留。** 通过指固定源码语义与有限概率核对满足预声明预期，不表示这些异常现象已修复，也不表示真实 Omni 模型质量或训练梯度已通过验证。

科学源码固定在 [f7f630348e9f8c237b5b693fc71a9f2d60744739](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7f630348e9f8c237b5b693fc71a9f2d60744739)，SOURCE_FREEZE SHA256 为 `d63b42bb250c6a67a793a04fca5efb54936f3893db85e647ecaf6fa73b27d985`。没有观察结果后的科学重试。

## 真实终态与范围

唯一科学作业是 `1a29a10501b-d253-557f`：HeptaRuntime 权威终态 `succeeded / exit 0`，输出 complete、durable、terminal publication confirmed。外层保存的实际 `Popen.wait` 返回 0；WNOWAIT 与 wait 的退出码一致，最终 `ECHILD`，没有回收意外后代，日志闭合通过。内外层均记录通过，26 项固定身份前后相同。

实际环境是 Python 3.14.4、Torch 2.14.0+cpu，Torch/interop 线程数均为 1。**NumPy 被 Torch 间接导入，记录值为 true**。整个真实模型模块未导入，真实权重、数据行、真实模型 forward、训练更新均为 0。资格按 AST 提取执行原 `sample_tokens`、`top_p_logits`、`top_k_logits` 和 `_sample`，使用无参数 Spy 提供固定 logits。BOA 151684 由无查表的假 embedding 接受，这不构成真实词表或 checkpoint 资格。

外层完整生命周期耗时 3.713513701921329 秒；内层整套有限资格耗时 2.2550127517897636 秒。这两个不同范围的时间不相加，也不是模型推理速度测量。

## 36 个有理数案例

四组 `(p,q)`、三个固定费用、三个选择器，共 **36 case / 144 个完整联合原子**。固定选择器的 24 个案例无偏；按抽中 token 的概率选择时，8 个案例有偏，4 个 `c=p` 案例恰好零偏。这里 `c=p` 只表示该案例费用的数值相等，求导时费用仍为常量。

在固定排序区域 `0<p<1` 且 `max(p,1-p)<q<1`，交付 0/1 质量减固定费用后的期望为 `p+q−pq−c`。完整两 proposal score 梯度为 `(1−q,1−p)`，只保留最终选中位置的 score 得到 `(1−q,1−c)`，差为 `(0,p−c)`。例如 `p=3/5,q=3/4,c=0`，对 q 的真实梯度为 `2/5`，错误保留法为 `1`。

这是一个有限选择责任反例。它没有证明真实 Omni 的任一训练接线已经使用错误梯度。原始 `DreamGenerationConfig` 的 temperature 默认值是 0.0，而 `DreamModel.generate` 包装器的默认值是 0.2；不能合并成一个“实际模型默认温度”。

`FRACTION_SUMMARY.json` 保留全部 36 个案例的解析、完整 score、保留 score、直接概率导数和偏差，按三个选择器分组。`FRACTION_CASES.json.gz` 另保留全部 144 原子的完整数值字段，解压后为 JSON；没有重新计算这些原子。

## 9 个原函数 Torch Spy 案例

共执行 8 次原 `_sample` 和 1 次独立原 `sample_tokens`，实际 **14 次 Spy forward**，低于预先声明的 25 次硬上限。

| Case | 固定设置 | 实际 Spy forward | 保存结果 |
|---|---|---:|---|
| 1 | entropy，单样本、单块、温度 0 | 2 | 完成 |
| 2 | maskgit_plus，单样本、单块、温度 0 | 2 | 完成 |
| 3 | origin，2 个新 token、块宽 1 | 1 | 首块内一次调用全局填完；RNG 变化 |
| 4 | entropy，2 个新 token、块宽 1 | 2 | 分块完成 |
| 5 | logits 始终选择 MASK | 2 | 固定步数后仍保留 MASK |
| 6 | batch 2、entropy、2 个新 token | 1 | 原第 593 行出现长度 4 与长度 2 的广播 RuntimeError |
| 7 | 单样本、5 个新 token、块宽 2、BOA 预填 | 4 | 两次当前块已空时仍改写块外位置 |
| 8 | 正温度；显式注入 Categorical.sample 异常 | 0 | 原 bare-except 使用 argmax 回退；这是故障注入 |
| 9 | step_ratio=0 | 0 | 返回未完成 MASK canvas；RNG 未变 |

Case 7 的实际两次越界改写分别是 block 0 / iteration 1 的位置 `[0,3]`，以及 block 1 / iteration 1 的 `[0,5]`。这些位置来自保存 trace，不是预先指定的并列 top-k 位置。Confidence 检查中最大绝对误差为 `6.938893903907228e-18`。

`TORCH_SUMMARY.json` 提供全部 9 个 case 的参数、输出、history、错误与检查结果。`TORCH_CASES.json.gz` 保留全部 9 个 case 的事件、tensor 数值、初末 RNG 和原错误内容；只把两类私有源码路径替换为逻辑路径。原始路径字节保存在完整私有包。

## 完整性与交付边界

原运行含 **67 文件 / 851,247 bytes**。两份 `ORIGINAL_*_MANIFEST.json` 是原清单的逐字节副本。公开投影再次核验全部 67 文件及前后不变；只读取保存结果，没有导入科学实现、Torch 或重新执行案例。

完整私有交付包为 `Hepta_Omni_Sampler_Qualification_20261221.private.tar.xz`，**102,204 bytes / 94 个成员**，SHA256：

`5c747e7c92cc6437b19c899056e6ab467510b3603eca3cbf755de89158202f10`

94 个成员包含 67 原运行文件、13 已发表源码/冻结、3 原始参考、9 份执行及来源记录，以及归档脚本和包清单。所有成员已逐字节回读，Library 保存成功；ROG 原始 67 件继续保留。94 不应误报成原科学输出文件数。

公开结果不含原 H 工具 nonce 或能力数据。`SUMMARY.json` 只投影必要终态字段；原 H request/start/terminal/read、完整 waiter 收据和私有路径留在 Library 包。后继局部菜单修复属于独立 SOURCE ONLY 候选，不能追认成此次原源码行为。
