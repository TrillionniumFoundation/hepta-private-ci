# 0.1B HCSN：16 步基座的独立 Value 角色头校准

本阶段完成了实际特征采集、训练内部时间块选择、角色头权重材料化和新 checkpoint 独立重载。所选模型是**训练均值头**，修复了 16 步模型的部分负偏移，但未超过初始未编辑模型。它是有来源绑定的常数回退头，不证明状态相关 Value 或 foundation 能力优势。

| 模型/角色头 | 外部开发终值数 | Value MSE（USD²） | 平均预测偏差（USD） |
|---|---:|---:|---:|
| 初始未编辑模型 | 9 | 204.717832 | +1.457011 |
| 16 步权重编辑后 | 9 | 439.871051 | −13.619999 |
| 训练内选择并材料化的均值头 | 9 | 245.775420 | +0.266033 |

后来父 campaign 已继续至 64 步；本 phase 始终绑定 16 步 SHA，不覆盖 64 步 Value。最新父模型结果应读取主 campaign 的独立回执。

## 数据和选择

使用 371 个 IB PAPER 已完成、输入绑定的训练终值，外部开发终值 9 个。它们是所选行为结果，不是反事实动作标签。来源缺少 settlement observed_at，因此只作回顾性研究。

训练均值 −7.928617 USD，开发均值 −8.194650 USD；训练标准差 50.697700 USD，开发标准差 15.674969 USD。16 步实际只呈现 16 个终值，呈现均值 −10.428680 USD，没有抽到最大亏损尾部样本。因此该轮退化不能简单解释为均值漂移或直接拟合极端亏损。

固定 HCSN 隐藏特征，候选包括不修改、训练均值、仅修正偏置、ridge 和向原头收缩的 residual ridge。ridge 强度为 `1e-6, 1e-4, 1e-2, 1, 100, 10000`，FP64 求解，截距不惩罚，特征标准化仅使用各内层拟合块。训练按时间分四块形成三次过去拟合/后续验证，排除跨界观察窗，以及父训练或 replay gate 已直接消费过 Value 标签的内层验证行。

选择目标是 observed USD 的 MSE，常数使用均值而非中位数。选择后在全部 371 训练终值上重拟合，先保存 `selection.json` 再计算外部开发指标；test 未采集、选择或评价。父表征及共享规范化保持固定，因此这是条件角色头选择，不替代完整流程的前瞻验证。

训练均值头 OOF MSE 为 3124.131670 USD²。两个纯输入对照（最后事件 8 维、完整窗口 146 维）的训练时间块选择也都选了均值。报告仅含汇总，没有逐笔原始回报。

## 工件和验证

Pocket4 根目录：`/home/alex/hcsn_stem49878/value_phase_results/0p1b_step16/`。

| 工件 | 字节数 | SHA-256 |
|---|---:|---|
| `base_checkpoint.pt` | 202082913 | `6eb5757d27fb55ccf7bae8c2c7db18d02f20ee3df70ba9a3a894d187551b81de` |
| `features.npz` | 767637 | `193261ad1f949414c3cb59d0c726643003ac00276646945298479bb604d45b13` |
| `fit/value_head_patch.npz` | 3841 | `2f772013673878c889a15fac5fef0fc39c2226273c4cfba5967f5cc606e42dc5` |
| `calibrated_model.pt` | 201624559 | `3a8122163cfa928cfbcc3b29113ea60db42ca9d138f7f1c10980e1d4b2fd103e` |

selection SHA：`7a76c0086f6a353fc50cdbaae97fed3fd962b4443e83d3bac40d34fe7f712e85`。

同一打开文件描述符完成 base 的 SHA 校验和加载。GPU 采集固定 batch 8、CPU 2 线程、原规范化与 parallel scan，共 380 个终值窗口，前向 25.992 秒。新模型真实改变 Value weight 1024 项和 bias 1 项；独立重载确认其他 **198 个 tensor 逐位相同**，source/normalization 绑定一致。独立 phase schema 不含旧 trainer/contract，不能误当 v1 resume。

## 源码

`tools/hcsn/rsi_stem_20261227/value_role_phase/value_role_phase.py` 提供 `collect`、`fit`、`apply`；`value_role_ridge.py` 提供纯 NumPy FP64 回归与训练时间块选择。完整参数及特征统计留在 Pocket4。

本地小模型资格跑通 collect→fit→apply，父文件保持原 SHA；ridge 与 primal 正规方程最大参数差 `1.18e-15`。真实 0.1B 材料化和独立重载结果见本目录 JSON。
