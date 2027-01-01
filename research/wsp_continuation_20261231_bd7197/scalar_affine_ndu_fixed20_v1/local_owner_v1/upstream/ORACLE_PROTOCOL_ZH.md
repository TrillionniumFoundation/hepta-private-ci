# 标量仿射 NDU：20例手写oracle冻结协议

## 当前状态

原主源码、R2定理及解码依赖已经只读静审；新增固定病例和组件检查器尚未parse/import/执行。当前实际结果为null，scientific_execution_admitted=false。没有模型、梯度训练、forward、solver、RNG、H、CLI、SDK、VM/native、参数写入或refs变更。Root后续独立审读并安排真实有界执行。

reviewed_originals/保留三份原字。ORACLE_CASES.json逐条固定20个输入/预期；oracle_source/fixed_scalar_cases.py只定义函数，没有自动病例构造或目标调用。future execute_fixed_cases需外层提供已经绑定真实文件身份的scalar模块和逐条持久化emit；本模块本身不拥有OS、文件或执行权限。

## 固定病例

S01–S03为v1=0的正/负/零均值斜率；S04的精确峰3/4；S05峰4/3且离散最优0x3faaaaab；S06同负符号的峰1/4；S07–S09三种正常/subnormal/MAX对称同值；S10低端零导数；S11峰在MAX外；S12单点MAX；S13零均值斜率但不对称距离；S14非单位beta/Delta的峰3/2。E01 PSD失败、E02 beta0合同外、E03反向空词区间。R01–R03为有理可手算的根式差符号。

默认beta=Delta=1、m0=0；S14明确beta2/Delta4。全部moment与保护词区间只是合成固定输入。合法病例的PSD与完整law可以在抽象两点变量上解析构造，但不读取或认证任何实际收益、模型或环境；目标源码返回的两个认证字段始终必须false。

所有预期来自REVIEW_ZH.md中的代数推导，不能在首个实际调用后改写预期、删掉失败例、放宽相等或追加搜索。每个预期错误必须精确匹配原ValueError字符串；未知异常保留并停止。

## 调用与记录

严格按固定次序执行20个API尝试：17次maximizer中14返回、3预期拒绝；3次radical函数均返回。组件逐例保存原输入、预期、完整原返回或异常、类型精确检查结果及计数，成功20条case记录。owner另写总结果和外部终态。8个内点case只由目标内部调用一次相邻目标比较；检查器不另调用目标来生成oracle。

4个内点例的词区间相邻，二分次数必为0；另4个内点全域例最多31。由原控制流，内点分支计数必须是 derivative=B+2、decode=B+5、objective=1；线性/单点0/1/0，左端1/2/0，右端2/3/0。总bisection≤124、derivative≤143、decode≤173、内部objective=8。以上是静态范围；实际B及时间只在执行后填写。

源码只上报analytic derivative-sign comparisons，不是autodiff或梯度训练。辅助根式的内部递归次数未仪表，不把3个直接入口或8个相邻比较误称全部函数栈调用。

## 大整数与资源边界

本固定集的输入有理分量最多301bit：次正规中点的v0=2^-300；MAX相关平方小于2^256。任意被解码F32的分子/分母各≤150bit。对抽象规范Fraction运算使用乘除B≤B1+B2、加减B≤B1+B2+1的保守递推：mean≤753、variance≤1357、scale≤1660、h≤753、导数平方差≤4371bit；两个mean差除beta*Delta后D≤2109，K≤7540，4D²s1−K²≤20962bit。因此32768bit足够覆盖本固定输入下这些源表达式的精确有理分量。归约不会增大该界。它不是全部4096bit输入、Python内部内存实现或native u512的资格，也不是已观察的最大值。

未来owner建议固定：单CPU、CPU5/6秒、AS256MiB，真实外层从创建至退出≤10秒；单文件≤1MiB、每case≤64KiB、整输出≤2MiB。当前组件未安装这些门，不能凭本协议就称已限额。owner必须在目标导入前绑定原解释器、stdlib、原三个源及本fixture、真实环境，前后核SHA；按原输出命名create-only，失败不重试，不再次调用20例。

emit须逐条write/flush/fsync并在成功返回后才计persisted。传输Fraction采用有符号hex分子、正hex分母，不经float。失败时保全整个actual_once原目录及stdout/stderr/intent/外部exit，不能以有无成功RESULT/ZIP决定是否收集前缀。未捕获信号的实际生命周期与总量门须由未来owner独立审核。

## 实际权重与NDU前提

这只验证固定有理moment上的离散规划机制。word区间与真实parent保护、半字到完整收益系数的因子、实际F64 consumer、费用/Reset/策略依赖law均没有由本组件补齐。即使将来20例通过，也不得启用接受或宣称全网络/真实金融NDU最优。
