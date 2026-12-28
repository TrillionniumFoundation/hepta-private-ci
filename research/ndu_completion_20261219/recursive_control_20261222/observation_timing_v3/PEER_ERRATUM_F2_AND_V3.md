# 观察时点同行勘误 F2 与 V3 最小修复核对

本补记修正原同行 bundle e7abfe90d0413e0c00fae3a31b2a05ad3e823712
（16250 B / 7fd5207ef2f70074778d046c4b923bae1e4826fc4a82ece2fd865b81ba3bedfe）。
原件完整保留，不能把原“没有剩余源阻断”继续用于未修复的 V1/V2。

## 发现与责任范围

Root 在构造 Function(V2) 时实际收到 SyntaxError: Unexpected token ';'，未进入数值函数。
V1/V2 的 case 对象字面量只闭合了内层 bounds，漏掉外层 c 的一个右花括号：

    原：upper:pack(bound.upper)};cases.push(c);
    修：upper:pack(bound.upper)}};cases.push(c);

这是本作者此前全文静态审漏掉的确定语法阻断。
此前30项检查只证明 V2 的指定替换与 V1 一致、失败报告接缝正确；
它们不是 JavaScript 语法验证，不能排除父源码已有语法错误。
原数学推导、严格翻转例及 Taylor 尾界审阅不因这一语法缺陷改变。

## V3 准确身份与实际检查

- V3 bundle：773029736970add68c55940b78e34be131e8e5cb。
- 20356 B / SHA256 859d4ed55c3d938d1b134a9ddd0526e4d5ec9d882430a727998fb1048aa78851。
- V3 JS：6963 B / 90500ac20d2e1664e97e5dbce49f5787cde0e2e7860bda587602c54ac40eadeb。
- 原证明仍为6517 B / 797a3a46f1948ea5fbd141e228f343b4733af72d0ed07441859d82535d4a6b25。

本作者完整读取五个成员、逐件核pin。
只存在一个闭合brace、函数V3标识及两个result schema版本替换；
正反向完整重建 V2/V3 原字一致，原输入、caps、证明不变。
失败记录保存原 wrapper 预占 reference_executions:1，
并单列实际为一次构造尝试、零成功构造、零数值入口。
该分类保留了原记录，没有把预占字段当作真实数值工作。

V3 所附 syntax_check 是 Root 的一次构造成功记录，reference_entry_invocations=0。
本作者没有另做 Function/eval、语法构造、参考入口、Rust 或 H 调用；
这里不将 Root 的成功构造冒称本作者独立执行。

## 修订结论

已确认最小 V3 修复了原对象字面量缺失的闭合brace，且没有夹带数值/输入/预算变化。
本作者的结论限定为上述完整差分与保留证据核对，不预报实际断言结果或操作计数。
唯一数值入口仍由 Root 按冻结 V3 执行，结果及可能的失败前缀须另存。
现有 Rust information_timing 回归不需重跑，也不因本参考语法错误被判为代码回归。
