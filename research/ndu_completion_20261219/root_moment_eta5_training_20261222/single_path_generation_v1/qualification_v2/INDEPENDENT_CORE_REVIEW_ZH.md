# 单路径生成器 v2 非零资格修订：限定独立复核

## 结论与范围

原 v1 的 F1（零参数资格无法识别部分 actor 特征误接及丢弃图像修正）已在这次源码修订的限定资格范围内补齐。完整读取的三 Python、两份案例/预算、两份精确 patch、范围文档及核心索引，未发现新的确定阻断。这里的“补齐”指预定非零资格和独立参考门已经写入源码，不是已经运行或通过资格，更不是所有模型、batch/rank 或真实权重上的等价证明。

本次读取和首末比对共 15 个不同不可变 blob、116931 B，含 9 个 v2 对象、5 个精确父目标及原模型全文。完整身份在 READ_IDENTITIES.json。未执行 Python、AST/import、Tensor、模型、16 例、Q52、原树、H、宿主写入或 Git ref。只进行了文本读取、SHA/长度、字面差分重构和整数费用核算。最终外层 v2 入口、AUTH、map 尚未纳入本报告。

原 v1 及其独审保持不变；原独审 MF 为 47bfcea13799b7e58d13790c4bff01a1e1440a2a。本报告不将未执行的 v1 记作实际失败或通过。

## 精确差分与原计算保持

三 Python 合计 10 hunks、+121/−30；两计划另 16 hunks、+72/−28。五目标全部从固定 v1 父文正向重建等于新全文，逆向重建等于原全文，没有模糊匹配。

| 目标 | hunks | 新增 / 删除 | 作用 |
|---|---:|---:|---|
| single_path_support.py | 2 | 3 / 3 | work schema、actor_features、float_export 帽 |
| single_path_generate.py | 1 | 3 / 0 | 在原 actor raw feature 后预约并导出 96 个值 |
| single_path_cases.py | 7 | 115 / 27 | 非零固定模型、输入、参考观察和完整收费 |
| CASES_AND_ORACLES.json | 7 | 41 / 14 | 原 16 名称、非零预期与观察计数 |
| BUDGET_BOUND.json | 9 | 31 / 14 | 只补导出与对应事件、参考观察 |

从新 generate 删除这唯一新增的三行后，与原 v1 全文逐字相同。原五路径算式、actor mean/scale、同一次选中模型、Q52 票、legal mask、token/image 返回、预付 MAC、失败保存、无完整树调用等逻辑没有替换。新增导出读取原 feature，不把重建的 feature 写回计算图。

## F1 的实质修复

固定 fixture 的 generator 每个输出行有一个非零二次幂系数，bias 和输入为预先写定的 dyadic 数；actor 六项非零，mean 非零并依坐标周期变化，scale 为 1/2、1、2。没有随机初始化、真实权重输入或执行后搜索 fixture。原公开输入前 64 坐标非恒定，后 64 坐标为交替 visibility bit，不读 target、label 或真实数据。

T 和 I 的初始 token 改为 9；T 的后继 token 为 0，TI/IT 为 9。原五条路分别要求 leaf 0、100、119、219、229，以及实际对应 token，不能只以 route 字符串通过。P01–P05 还要求每幅输出严格位于 (0,1) 且非恒定。P06 用三个整体模型的 image-head offset 核真实整模型选择，保持六个 uint32 整数边界。

P08 仅一次调用固定原 model.tree 和 action_probabilities；reference_calls 在调用前核零并递增，646432 MAC 在调用前预约，返回后登记。前七组的候选调用仍将完整树接口替换为指定抛错函数，P08 才删除这些实例属性恢复原实现。参考读取原 tree 的 x0/xt/xi、p0/pt/pit 和原 action_probabilities，未调用候选 actor/helper 构造预期。

完整比较内容是：

- 五幅实际 64-word 图像对同一次原树的五幅图像。
- 九份实际 96-word raw actor features 对原树 x0/xt/xi 的对应 i/j 行。
- 十七个实际概率节点的 107 个 F64 字值对原模型节点。
- 原独立 Fraction reference_node 的 counts，以及直接累计整数区间的 selected 索引。

额外的敏感性门要求 p0 非均匀、pt[9] 不等于 p0、pit[0] 不等于 pt[0]；I/TI/IT 的参考图像必须与 draft 不同。原“算了修正却丢弃结果”的盲区在这一预定点上会被图像门识别。初始 token 9 也使只取 token 0 的错误不能依靠原全零输入蒙混。

feature 90:93 另用手写常量核 used/spent：a0=(0,0,5792)、at=(1,0,9280)、ai=(0,1,11008)，都使用 (18000−spent)/18000。原模型来源同时确认 at 的 selected/confidence 来自 pt_i，ai 来自 p0/i。h、token one-hot、image 等前 90 坐标没有因 actor alpha 稀疏而省略比较；它们仍在完整 96-word 门内。

## 费用与失败边界

原 16 个案例名称逐字保持；预定 18 generate=10 返回+8 指定拒绝。五路 MAC 合计55936，P06/P07 与最后部分拒绝再36480，路径92416；加唯一参考646432，仍738848。Q52 编译29次，ratio/div 预约各185，未增加模型、逆向或原树调用。

15 个 reached actor 各新增96值，即1440个 float_export/11520原始字节；原185个概率导出仍在，core 总1625。逐路径 float_export 为109/218/218/208/218，事件60/87/92/84/91，均低于原96事件帽。每次 feature 导出仍由 Ledger.call 先核余量、预约，再执行；失败保留 attempted、returned、events 和 first_error。

资格参考观察独立预留36次/1611值：实际图像320、参考图像320、参考 features864、参考概率107，共12888原始字节。它们不与 core 的1440抵消，也不是第二次前向。observed_values 在转换前核次数、剩余值数和 deadline，返回后登记，并再次核 deadline。正常末门逐项要求 attempted=returned、36/1611 精确总数；发生异常保留部分记录。

P09–P15 仍要求第一 linear 前拒绝；P16 仍先实际支付6080，然后在 text_refiner.0 的2880 MAC 之前拒绝。原8个指定错误类型/消息、未运行后缀、参数无梯度门保留。本报告没有运行任何反例，也不以手算预期代替实际结果。

## 数值与适用限制

图像、raw features 和节点概率都通过 Python float.hex 的完整字值等式比较；有限值域下该表示保留 binary64 值与零符号。未改成 allclose 或容差。稀疏二次幂 fixture 减少多项点积归约的干扰，但不证明 native 单行、10行、100行 kernel 必然逐位一致；任何实际差异仍会如实使资格失败。

非零 fixture 的部分 actor 系数仍为零；这是一组确定、可证伪的路径资格，不是覆盖任意参数的完备测试。真实三权重与旧 snapshot 的逐位一致、票条件均匀性、decoder 完成、完整物理费用和 general batch/single-path 等价仍未证明。返回中的 image_matches_old_snapshot、physical_budget_pass 和外部票生成成本仍保留未知。

最终运行入口必须消费这三新源码、两新计划及新 work/qualification schema；本报告尚未读取该最终接线，不能据核心复核自行派发。
