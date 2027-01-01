# 固定正锚点全时间误差资格核

此目录将R6的Laplace首达/更新理论变成标准库复数区间积分程序。它直接比较累计变换，并保留确定不应期、reset正投影、显式高频尾及首次上出口预算。

**当前状态：源冻结待独立静审，科学执行0。** 不能把源存在或原36点成功称为本轮全时间门已过。

- THEORY_ZH.md：数学对象、同一表达式二阶导数、单格严格上下界和原语证明。
- PROTOCOL_ZH.md：固定12项、门、请求/资源上限、失败及未覆盖口径。
- arithmetic.py：48位外向Decimal和带严格余项的复指数。
- model.py：复变换、正分母交集、固定细分与尾。
- qualify.py：源/实际资源准入、同一执行的完整结果及失败保存。
- SOURCE_MANIFEST.json / STATIC_CHECK.json：源码身份与仅AST准备记录。

未来已审包装中的唯一入口为：
`python3 -B qualify.py --output <新的独立输出目录>`
该命令必须已具备协议要求的实际资源限制；当前未获本目录科学执行放行。

结果若记录fixed_majorant_obstruction，只代表固定充分界无法达到门；fixed_refinement_unresolved表示固定细分预算尚未闭合。两者都不等于真实CTMC空间误差超门。原全x吸收角点反例和未资格的全时间F64/梯度合同继续保留。
