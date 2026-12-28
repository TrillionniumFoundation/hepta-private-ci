# portable 两个保存 owner 的严格值桥 V1R1（SOURCE ONLY）

V1 保留为不可改的历史源码，其 outer 的 PROCESS／RECEIPT 普通 float 无法通过整数／显式词投影，数学即使成功也不能正常封口。V1R1 仅在运行元数据入口把五个实际计时／CPU float 保全为显式有限 binary64 `f64_le` 原字；它们是秒单位测量，不是数值区间界。`words.canonical_json` 的严格类型门、整数区间核心、科学矩阵、预算均不改。run key 独立为 v1r1，来源与精确差分在 revision/；此修复未执行任何候选或区间函数。

本包把已发表portable policy-only图的两组保存owner接到有界整数区间评估：固定48训练行、完整21节点/21路径、原费用位置、全J/H context CE。不重新训练、生成、量化、差分或读新目标。

重点是有限实数值保证：`J_after.lower > J_initial.upper`与`H_after.lower >= H_initial.upper`。它们与原F64 Mode A指标分列；未来结果可阴性/inconclusive，不能据此改精度或挑新点。LH50/LJ90原稿是条件性smooth reference，不用于认证原梯度或Armijo。

root须先审本源码/协议并填实际binding。模板execution_authorized=false，MF未知即拒绝。作者仅AST/compile-only和字节身份检查；未来是一项新的interval numerical evaluation，不叫“0科学只读”。

## 源码

- `saved_input.py`：旧stream惰性准入，owner/forward/metric真实receipt join，原Fraction与F64词分列。
- `words.py`：整数binary64解析、ties-to-even表达式投影。
- `dyadic.py`：固定192bit有向运算、exp/log解析尾、exact cubic bracket。
- `values.py`：同一policy owner的完整两步J与21路径H。
- `experiment.py`：固定两owner×48训练行与完整返回。
- `journal.py`：完整call耐久、failure prefix、全档读回。
- `run_once.py`：唯一入口、资源门、绝对数学/关闭截止。
- `verify_saved.py`：后续原字/结构/计数独立readback，不重求区间。

实际保存输入pins在`metadata/INPUT_PINS.json`。旧model等源及root smooth-reference两文仅作不可执行来源置于`origins/`，不会由新candidate导入。旧实验、N7、H2、JointRawGain均未修改。
