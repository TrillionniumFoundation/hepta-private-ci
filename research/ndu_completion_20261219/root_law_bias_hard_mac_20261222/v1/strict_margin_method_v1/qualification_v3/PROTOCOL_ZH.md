# strict03 有限资格：单独可派发源码

## 阶段与固定来源

本稿只做源码/AST/字节冻结，尚未 import、运行资格、求解新LP或调用模型。
两个数学核逐字来自已发表 f94dc028cdbcd8edf136ad93b2b710567a76373e / strict03 manifest134948cd…。
Owner 原字节来自已实际使用的 S2；stdlib runtime沿用原158件固定身份，实际启动前后再次核对，不假称已经捕获未来环境。
本包只能 phase=qualification；没有真实三seed读取、方向派发或模型端点入口。
后继三seed driver另行冻结/审阅/授权，只能复用此资格覆盖且字节相同的数学核/slot算子，不能继承新驱动本身的运行结论。

## 34 个预定边界

保留8个手算LP/零行例、15个坏证明、2个坏输入、3个回调中断/禁止恢复，共28例。
第29例使用1/(2^16383−1)、1/2^16383：输入各≤16384 bit，但L1和既约分母32766 bit。
分别要求producer与独立verifier报fraction_bit_cap、记录真实最大位数、保持unresolved；不扩大分数上限。
新增4个字值例：零baseline精确步；2^49偶数尾位半途向下；2^49奇数尾位半途先向上再一次内向；2^53吞掉小步。
前者通过四个参考字值margin，后三者应保留formed但不qualified；没有端点评价。
第34例把保存slot的布尔qualified改成整数1，必须被整字段严格类型比较拒绝。
6个合成maxmin完成、2个零行完成；12个新solver入口、3个禁止state复用入口，共15次函数入口，8次正常返回。另4次合成slot形成、5次子侧slot核验。
这些是固定控制流的有限计数，不是实际模型MAC，也不意味着三seed κ必为正。

## 字值算子

d=u/16，t=2^-k，k=0..7。每格从同一原bias精确形成b+t d，一次RN-even，若超出实际半径tr则最多一次nextafter向b修正。
保存初次舍入字、最终字、全部实际s、四个有符号内积、half-margin、误差界、Armijo参考量和字节SHA。
完整合法证明由独立verify_saved先核；slot接口的positive proof条件不替代这项证明准入。
实际线性门为 a_i·s≥trκ||a_i||1/2，四行是(g0,g1,g2,−c)。所有运算仍≤16384 bit；超限是未完成，不是候选被模型拒绝。
独立slot核验不用producer的float(Fraction)结果生成法：用精确距离、相邻binary64与偶数尾位验证保存的RN字，再核一次内向修正和全部字段。
保留±0、subnormal和极限有限值的字值检查；本次有限例并不宣称穷尽所有binary64边界。
原实际五门仍是strict root CE、quality非减、pixel非增、参考1/4 Armijo、实际路径MAC非增，本资格不执行或更改它们。
不填未知曲率、量化/bridge余项，不把连续参考梯度叫作q+梯度，不保证有限8格会接受。

## 原预算与费用

外层H120s/CPU100/512MiB；child60s、owner75s、完整父核验110s，顺序严格；禁止自动增加。
输出原256MiB，worker保留32MiB给终态；单JSON16MiB、stream原始128MiB、单行8MiB、callback总数100000。
算术核保留每solve20000pivot、700000000登记mul/sub/div、16384 bit；每独立ProofArithmetic最多20000 checked值。
proof checks、tableau操作、字值算术、父端独立核验、CPU/wall、IO各记各的范围，不合并伪称物理MAC。
reservations在对应工作前fsync；所有完成pivot、原始病例、验证观察和预期失败都完整追加；没有只存成功摘要。
计费检查包括失败与partial；资格预定中断的未完成state原样保存，而不是把它当成零最优。

## 真正执行准入与退出

root先逐件发布完整源并正常ref内容/blob读回；生成实际source-publication receipt。
REQUEST_TEMPLATE只允许填实际SOURCE_FREEZE SHA、正常ref和publication receipt SHA三个身份，其余host/key/args/caps固定。
python使用原/usr/bin/python3.14、-I -S -B与固定pycache目录；拒绝-O，必须little-endian/binary64与FE_TONEAREST。
源码/输入/运行库身份完整前后核对；动态导入不能离开被冻结source或stdlib映射，禁止numpy/torch。
实际owner独占一个新会话的child，保留未收割leader的group身份后清理，最后必须kernel ECHILD；不按猜测PID清理他人。
parent独立复核保存8个精确最优证明、派生位数拒绝、4个RN/内向边界与布尔别名拒绝，并核所有case/verifier流、完整IO与输出闭合。
所有原日志和失败保留；函数complete、child0或RESULT存在都不是最终资格。
父/子在最终manifest与stdout之后仍核deadline；即使先写success而最后截止失败，实际非零必须阻断。
只有root取得实际H0、complete/durable/confirmed、stdout/stderr双EOF、parent0/child0/ECHILD、完整保存核验通过，才能发布资格。
失败或UNKNOWN保留同一目录/任务，不换key重放；三seed LP仍需另一次明确授权，不自动串行启动。
