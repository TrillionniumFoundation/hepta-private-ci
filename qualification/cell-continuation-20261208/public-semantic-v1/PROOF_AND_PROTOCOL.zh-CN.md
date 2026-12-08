# 公开语义验证器：实施前证明与 DEV 冻结

本文件及 PROTOCOL.json 在实现验证器之前提交。协议 SHA256：
`c654975724b9e13bb07236da2aa4ff1210879bc705fa7c72f6746dd9abf485c6`。
对象是强普通符号控制；没有 Hepta 范式优势、学习收益或 native 授信结论。

## 条件结论

只接受一个无 decorator/default/annotation/type comment/额外语句的 `solve`，
具有一个普通位置参数和一条 return。AST 白名单之外返回 UNKNOWN；不推断程序错误。
输入仅为公开 view 与明确公开 domain，不读取隐藏测试或历史标签。
证明条件是标准 Python builtin/runtime、精确 builtin 类型、顺序求值，
且调用期间无外部修改输入列表。仅证明正常返回时的值；不证明终止、资源充足或外部 effect。

### 仿射夹紧

规格限定为公开模板的整数 a、b、lo、hi，且 lo <= hi。
输入域是 `type(x) is int`，不包括 bool 或 int 子类。
允许 return `min(hi, max(lo, a*x+b))` 或 `max(lo, min(hi, a*x+b))`；
整数常量允许单层正负号，乘法的常量和绑定参数可交换。
参数名变化只在 AST 绑定位置匹配；不得遮蔽 min/max。

证明：精确 builtin int 的乘加在正常返回时得到数学整数 a*x+b。
令 y 为该整数；分别按 y<lo、lo<=y<=hi、y>hi 分三类，两种夹紧式均得到规格值。
不含其他调用、名称、操作符或副作用，因此 AST 检查给出该窄语法的值语义证明。
Python 文档说明整数的任意精度语义及 bool 与 int 的继承关系，故守卫须用精确类型比较：
[Python 3.12 builtin types](https://docs.python.org/3.12/library/stdtypes.html)。

### 单次前缀移除

输入域是精确 builtin list，其每一项均为精确 builtin str。
允许一个无过滤/异步的列表推导：`s[k:] if s.startswith(p) else s`，
迭代公开参数、使用单个绑定名，p 必须与公开规格的字符串常量相同，k 必须等于 len(p)。
参数与局部绑定名的变化不改变字符串常量；不进行文本级全局替换。

证明：对每个输入字符串，startswith(p) 成立时切掉恰好 len(p) 个字符，
否则返回原值；无过滤的单层列表推导维持输入顺序和长度。
空前缀时 k=0，切片保持字符串值；Unicode 使用 Python 字符索引，不用 UTF-8 字节长度。
依据 [字符串方法](https://docs.python.org/3.12/library/stdtypes.html#str.removeprefix)
及 [表达式与列表推导语义](https://docs.python.org/3.12/reference/expressions.html)。

## 实施前边界

固定 12 个公开手工 DEV 程序、58 次 solve 调用、每程序一个新子进程，单次超时 2 秒，
全阶段最多 60 秒。6 个预期条件证明、6 个预期 UNKNOWN。所有失败均保存，不自动重试。
覆盖正负系数、绑定改名、反向夹紧式、空/Unicode 前缀、错误切片长度、替换所有出现、
builtin 参数遮蔽和有副作用的 annotation。另以纯静态测试覆盖精确类型、defaults/decorators/
annotations/额外语句、lo>hi 与非法公开字段。未知语法不是错误标签。

饱和反例固定 a=3,b=10^9,lo=-7,hi=3，两个 mutant 在整数 [-8,8] 的 17 点均饱和为3。
同一公开整数域中的预定 witness x=-333333334，使正确值为-2，乘括号 mutant 为3，abs mutant为2。
每个 mutant 仍只执行一次程序，其18个输入逐项保留并分别报告格点与 witness 分组。
这证明有限格点通过不足以获得语义证明；不会接触 pending978/pending977 cohorts。

有限测试失败概率还需独立绑定 checker、suite 检查数、抽样依赖、是否放回及失败事件聚合规则。
仅输入范围与分布 ID 不足以转移跨预算校准。本语义工具不填补该概率合同缺口；
所有 qualified_risk 均保持 null，完整 normal-return proof 也不产生 native/adoption/effect 权限。
