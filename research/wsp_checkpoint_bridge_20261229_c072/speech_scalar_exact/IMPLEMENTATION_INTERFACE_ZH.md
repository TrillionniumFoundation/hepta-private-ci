# 阶段 B 纯数学实现接口（执行前准备）

本目录新增六个标准库模块，只有定义；当前未导入、未运行公共控制、未读取真实 TRAIN、未求解 k。准备时仅做 Python AST 语法检查、行数与字节身份记录。完整输入/资源/阶段 A generation 绑定、启动和回执由单独 runner 负责，以下不是执行授权。

## 固定常量与依赖顺序

按 `scalar_arithmetic`、`scalar_bounds`、`scalar_moments`、`scalar_objective`、`scalar_search`、`scalar_controls` 顺序从精确源字节装载；无第三方依赖、文件读写、网络、ctypes 或模型导入。每个复杂模块小于 500 行，无 future annotations。

`scalar_bounds.build_bounds()` 构造 degree25、a=7/20、Q48、Q128 和实际 binary64 beta 的精确比。完整残差保留到 50 次；所有固定界由 Fraction 构造。`verify_preparation(bounds, parsed_json)` 应对比原 `PREPARATION_EXACT_CONSTANTS.json` 的全部有理数字段、13 个系数和所有非零残差；其中 approximate_display 不用于计算或判定。除原误差常量外新增已推导的 F 值误差 `EFvalue=EY/2+beta·EY(2+EY)/2`。

## 数据接口

外层先核原阶段 A 全局成功 RESULT、每臂 baseline/A64 门、完整字段和整包 SHA、source/generation/样本顺序，随后仅解析 raw LE 捕获文件。当前数学库不替代文件身份验证，不自动发现或选择新文件。

每一 speech 样本调用：

```
integer_moments(z_words, targets, valid_length, bounds, guard)
sample_polynomial(moments, bounds)
```

`z_words` 是该行原 f64 字节按 u64 解出的整数序列，`targets` 是原 i16 整数序列，`valid_length` 是原有效前缀长度。真实 runner 必须强制每行 4096 坐标、每臂 64 行；库为小型公开控制允许更短序列。float 输入不接受。有效 z 逐个按 IEEE 二进制形式解码为整数比、精确核 A64、最近偶数量化至 Q48，再核半步误差和 |q|≤7/20。

目标范围为 signed int16，padding 目标必须为零；padding z 不参与域检查或矩。这允许公开控制在 padding 放置 NaN word 来证明未将它误计入有效样本。有效 NaN/Inf 一律拒绝。原 int16/32768 能被 F32 精确表示，阶段 A 已另核原 F32→F64 归一化。

返回 Q 的 0..50 次整数和、原 target integer×Q 的奇次 1..25 和及目标平方和；明确长度分母、Q48 和目标 2^15 尺度。展开得到 51 个 Fraction 系数和 50 个精确导数系数。禁止发布原行字节或这些私有逐行矩；runner 可保存私有证据、公开聚合计数及身份。

## 值、导数和搜索

从 image_y 的 raw f64 words 用 `exact_binary64` 解出 64 个 Fraction，核范围 [-9/4,-1/4]；与 64 个已验证 speech 多项式构造 `FixedSpeechObjective`。`evaluate(k)` 接受精确 k∈[0,1]，返回 F/F′ 的有理区间、近似多项式均值/方差/导数分子、Q128 平方根包围及统一误差。它不调用 tanh、求隐式 U 或任何模型。

`solve_concave(objective.evaluate, guard, on_evaluation)` 固定先评 k=1，再按需评 0，最多 48 个二分点，总评估至多 50 次/臂；全局差距门固定 1/10^12。端点导数能证明最优时差距为 0；否则必须通过凹性切线界。区间跨零而未通过门或用尽 48 次时返回 unresolved，selected_k 为 null，不增加精度、degree 或次数。

返回精确 dyadic k、每点 F/F′ 区间和差距、baseline 和选择点值区间及其差。选择 k=1 时相同函数点的差精确为 0。数学差距合格不自动保证实际写回改善；`selected_improvement_lower_nonnegative` 单独报告，阶段 C 的实际 TRAIN 不退化和恢复门仍必须执行。

所有判定使用 Fraction/整数；`outward_q128` 仅将输出区间向外舍入用于紧凑公开记录，不参与分支。`guard` 和事件回调由外层提供；库不重试、不捕获实际输入错误后切换算法。

## 公共控制与限制

`run_controls(bounds, on_control, guard)` 声明 28 个具名控制，其中多个固定子案例。覆盖正负 ties-to-even、binary64 次正规及 NaN/Inf、Q48 半步、sqrt 完全平方/相邻 Q128 端点、正负倒数/向外舍入、完整 ODE 残差、masked 精确矩与直接 P/导数恒等、错误 derivative 系数拒绝、固定二组 NDU 矩恒等、端点/内部/平坦凹函数、导数含零和固定 48 次耗尽的不确定状态。

最后一个负控制故意给已知二次函数错误的导数 oracle，独立用该函数真实差距揭露错误选择。它不声称通用 controller 能鉴别任意伪造 oracle；真实路径必须由已审 `FixedSpeechObjective` 和真实绑定输入提供导数。已知二次函数的内部点和错误 oracle 都是公开合成控制，不是 TRAIN 最优 k。

最坏输入规模是四臂×64×4096 个有效坐标；每个坐标累计 51 个幂矩、生成 50 次整数幂乘法及 13 个 target 交叉项。最多 200 个搜索点评估。这是执行前循环上界，不是测量时间或成功承诺。资源不足、算术/输入失败及不确定均须保留原状态，不能自动增加预算重跑。

阶段 B 证明的对象限于固定捕获 z 与经验律的实函数。实际 round(kW)/round(kb) 图、全模型曲率、未见数据、其他参数族、生产 NDU 或收益均不由本库推出。
