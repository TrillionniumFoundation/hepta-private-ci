# v4：固定物理输入极贴边精度的实际修补

2026-12-09（America/New_York）。这是新入口与新资格记录；v3 源、84 个原输入、
原 nominal-decimal / exact-binary 压力记录和原主验收门均未修改。

## 实现改变及其原因

v3 的极贴边失败主要来自先把边界 b 舍入为 binary64，再求 log(V/b)。
在 x=log(V/b) 极小时，价格 E~A x² 的相对误差被约 2/|x| 放大，
固定 V 的一般参数梯度被约 1/|x| 放大。只是提高局部积分精度无法消除
这一坐标误差。完整推导在 hx_fixed_v_conditioning_v4.md。

新入口明确区分：

1. 显式 log-margin x：继续用原 v3 float64 平滑价格/梯度图，x 是独立输入。
2. 固定物理 V：同时以 64 位、96 位十进制精度，通过 forward dual 计算
   完整有限期限边界及九参数导数。在 96 位中先算 log(V/b) 与 -b_theta/b，
   再将它们转为 float64；价格图内的 b、b_theta 和 recovery 一起替换。

实现中没有参数有限差分或 mpmath.diff。后者只用于独立验证。固定 V 总是走
高精度坐标路径，没有再加 margin 阈值和第二个硬 splice。高精度边界按全部
九参数的不可变 tuple 缓存，参数改变后重新计算。

## 预先固定的 138 个 case 已全部执行

- 保留原 84 个 case，其中 66 个主 case、18 个固定 V 压力 case。
- 新增同六组参数、x 为 1e-12 / 1e-14 / 1e-18 / 1e-24 的 24 个 case。
- 新增每组边界最近 binary64 值及其上下各两个相邻值，共 30 个 case。
- 总计 1,242 个金融参数梯度比较，另含价格、输入梯度及独立 b/db 比较。

独立 oracle 仍是 80 位原 general closed resolvent，加 mpmath.diff；
所有参数及输入都从精确 binary64 点进入。它不调用 v4 boundary 或 local GL。

| 指标 | 原 v3（exact-binary oracle） | v4 |
|---|---:|---:|
| 原 18 个压力 case 最大价格相对误差 | 0.9236317968 | 3.79864e-15 |
| 原压力 case 最大九参数相对误差 | 0.3869505387 | 4.01421e-15 |
| 全部 56 个正 margin 压力 case 最大价格相对误差 | 保留逐行对照 | 5.13954e-14 |
| 全部正 margin 压力 case 最大九参数相对误差 | 保留逐行对照 | 1.22425e-12 |
| 全部正 margin 压力 case 最大输入导数相对误差 | 保留逐行对照 | 5.11888e-14 |
| 66 主 case 最大 normalized price 误差 | 原结果保留 | 9.35156e-12 |
| 66 主 case 最大 normalized 九参数误差 | 原结果保留 | 1.69828e-9 |
| 高精度 b 及九导数对独立 oracle 最大 normalized 误差 | — | 4.20399e-80 |

138/138 通过预定门。新增的边界邻近值中有 16 个位于停止侧，正确返回停止
扩展的零值及零一阶导数。17 个 continuation case 的真实负值被保留；
它们包含先前判定不合经济 admissibility 的 smooth-fit 候选，不能把数值通过
重新解释成这些参数具有合法非负股权价值。

原 nominal-decimal oracle 的约 39% 参数误差、93% 价格误差仍保存在 v3 记录
和 binary 附录中；本表使用相同实际 binary64 输入点作 v3/v4 公平比较。

## 成本实测

正确性参考执行用时 11.14 秒。计时独立于高精度 oracle，按预协议进行了
三次交替顺序的原 84 输入 warm-cache pass：

| 标量参考成本 | 中位数 | 最小值 |
|---|---:|---:|
| v3，84 输入 | 0.07867 秒 | 0.07702 秒 |
| v4，84 输入 | 0.10317 秒 | 0.09941 秒 |
| v4，一组九参数冷缓存 b/db | 6.57 毫秒 | 5.64 毫秒 |

这份 Python 标量参考的 warm pass 约慢 31.15%。18 次冷边界样本的最大值为
61.64 毫秒，原始抖动未删。训练中每次改参数会失去该参数组的缓存复用；
不能拿 warm-cache 成本代替每次更新成本。上述结果没有证明 GPU 吞吐、
训练加速或大网络优势。

## 已支持与仍需保留的边界

本轮闭合的是：**指定六组参数和固定 138 输入上，fixed-V 极贴边价格及一阶
参数链的数值缺口。** 这个判断不再依赖会掩盖小量误差的 normalized 主门，
而是通过预先规定的压力相对误差门。

实际 API 拒绝不正/不有限边界、64/96 位 normalized 一致性大于 1e-45、
以及非零固定 V margin 小于 1e-30 的输入。双精度比较是数值审计，
不是区间包围或全参数域形式化误差证书。特别是边界本身极小、J 参数极端、
首阶系数退化或参数梯度经过零点时，不能根据本有限网格推断统一相对精度。

外层价格仍继承 v3 的 smooth GL/cutoff/blend 与一般域 J primitive 资格：
J 使用解析积分偏导，不声称它内部全部浮点分支均已逐指令作字面 AD。
未补全任意二阶训练导数、任意参数组合的 interval proof 或向量 GPU kernel。

显式 x 可作为神经状态，但这是清楚声明的模型变量选择；若真实状态是 V，
必须保留 x=log(V/b(theta)) 的链式依赖，不得把固定 x 当作固定 V。

## 产物与身份

- HX_PRICE_GRADIENT_V4_PROTOCOL.md：执行前协议。
- hx_price_gradient_v4.py：create-only 新入口与高精度 forward boundary。
- qualify_hx_price_gradient_v4.py：独立资格与成本脚本。
- hx_price_gradient_v4_results.json：全部逐行数据、环境、源 SHA、原 v3 SHA。

结果 SHA256：
301a1c4e28907b3227abb45e7ff836c0997252c9da5c7e5fb3fb6d2256b833e2。
执行后重新读盘核对，新源 SHA 与全部原 v3 冻结依赖 SHA 均匹配。
