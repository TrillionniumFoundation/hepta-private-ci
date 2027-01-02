# 成对混合法则 NDU 曲率：独立审查与精确参考

本包独立审阅 Root 的固定两法则混合定理，结论为 **PASS**。原文原字保留在 `basis/THEOREM_ZH.md`；其 SHA-256 为 `7b9483d22a5e607e9c8a1efd03f782d7f653faec8018abb718cca05b2df810f4`。审查范围、边界和七项证明检查在 `INDEPENDENT_MATH_REVIEW.json`。

## 已证明的结构

当完整母支付与候选支付、两个概率法则、共同风险参数和同一个混合参数都固定时，非仿射成对增益的曲率至多有两个不同实零点，内部驻点至多三个。因此两个端点加这些驻点足以覆盖全局最小值。常数仿射函数有无穷多个最小点；“端点足够”不等于最小点只有两个。

`source/paired_curvature.py` 只实现有理矩输入下的精确曲率符号、形式六次多项式和退化分类。输入两个矩三元组 `b,c,d`，不需要未知的均值常数项 A，因为 A 不影响曲率；代码也不会输出增益值。所有实际支付、法则、完整费用和因果身份仍须外部绑定。

## 本包未执行

16 个固定例的预期均为手算：10 个正常返回，6 个输入拒绝。这里只做了源码与文件身份准备；目标函数、Fraction 算术、病例、根隔离、模型、随机数和求解器均未调用。若执行 AST/compile-only，准确次数见 `LOCAL_SOURCE_VALIDATION.json`，这不导入目标模块。

“至多五个候选位置”是数学结构上界。本包没有求出这些位置，也没有实现五次浮点评估的全局优化算法。曲率为零不代表驻点。

## 文件

- `basis/THEOREM_ZH.md`：Root 原始证明。
- `INDEPENDENT_MATH_REVIEW.json`：对该原始证明的独立数学审查。
- `source/paired_curvature.py`：有界精确有理曲率原语。
- `FIXED_CASES.json` 与 `HAND_DERIVATIONS_ZH.md`：固定手算例及依据。
- `CONTRACT.json`：类型、位宽、输出量词、未来一次性测试要求。
- `SOURCE_FREEZE.json`、`LOCAL_SOURCE_VALIDATION.json`、`MANIFEST.json`：原字来源与源码检查。

参考实现是本代理新写的源码，尚待独立源码审查及 Root 唯一执行准入。不能以本代理对 Root 数学稿的独审代替对新实现的独立审查。
