# 多噪声 native 参考 worker 独立源码审阅

## 结论

冻结包 SHA256 为 34759eba7b50550632e9430ce4f636263fb8a0fc0e92a46a713b0174dd3923b2。15 份源/执行器成员已全文静读，未发现所审范围的确定数学或实现阻断。两个 manifest、发布/授权/正常请求模板、16 组测试对应关系及原 29 成员小源码 ZIP 的 103 项身份和接线检查通过。

本审阅没有导入候选，没有调用 rustc、测试、forward、VJP、模型、codec、目标、远端作业或 Git。原源码不变。未来编译/数值测试均未在本收据中记为通过。

## 前向与反向

源码采用固定 h 的两点轴向创新：
\[
\bar c=\frac1{2m}\sum_j(c_j^++c_j^-),\quad
z_j=\frac{c_j^+-c_j^-}{2\sqrt{mh}},\quad
(1+\beta h)y+\kappa h y^3=\bar c+h\ell-\nu hR(z).
\]
分量模型 \(R=\sum_j\tanh^2z_j\) 与径向模型 \(R=\tanh^2\|z\|_2\) 明确分开，多维时没有互称等价。令 \(g=\nabla R\)、\(D=1+\beta h+3\kappa hy^2>0\)，实现为
\[
\partial_{c_j^\pm}y=
\frac{1/(2m)\mp\nu h g_j/(2\sqrt{mh})}{D},\qquad
(\partial_\ell y,\partial_\beta y,\partial_\kappa y,\partial_\nu y)
=\frac hD(1,-y,-y^3,-R).
\]
child 两侧符号和全部四系数条均正确。seed 乘同一隐式伴随 seed/D；负 seed 的 child bars 可为负，零 seed 独立核零返回。数值 unit child partial 若为负，直接拒绝而非 clip。coef bars 不被强制同号。

h 在本 ABI 固定，没有 h 余切。上游 h、系数 conditioning、状态、child、费用的依赖仍须调用方接回一次。费用不属于本 worker 的 raw C0 根，不能重复扣。

## 精确 166 位 CFL

两风险均有 \(|g_j|\le4/(3\sqrt3)\)。全域 child numerator 非负门为
\[
16m\nu^2h\le27.
\]
dyadic.rs 对输入 F64 字的精确二进制值判断。写 \(\nu=n2^{e_\nu}\)、\(h=t2^{e_h}\)，左整数 \(n^2t(16m)\) 的三个 mantissa 各至多 53 位，\(16m\le128=2^7\)，因此整数严格小于 \(2^{166}\)。三片 u64 足够，u128 乘加中间值也不会超过其容量。

右边是 \(27\,2^{-(2e_\nu+e_h)}\)。先比位长，只有相等才构造有限右整数；subnormal 不会导致不受限的大移位。零、负零、subnormal、等号和相邻字的逻辑与 exact-word 语义一致。

这只是输入 CFL 的 exact 比较。普通 F64 的 tanh、exp、根与 partial 检查是独立门，不是全 IEEE 误差外包。

## 径向 near-zero、求根与数值范围

径向范数用 hypot 累积，仅 radius==0 走零梯度分支；不先平方把 \(2^{-600}\) 级非零范数丢掉。极小 radius 的 squared risk 可 F64 下溢，而梯度通过 \(2\tanh(r)\operatorname{sech}^2(r)z/r\) 保留非零量。这是声明的隐式数学梯度，不是对每条舍入机器指令的导数。

\(\beta,\kappa\ge0\) 使 F 严格递增。源码用 \(|rhs|/(1+\beta h)\) 的对称括号、固定 64 次二分，再验 D、finite、residual、child partial 符号与总和。返回括号与 residual 是普通 F64，不宣称定向舍入。VJP 对保存近似根处的方程求导，不是对二分比较分支求导。

## Max、并列与协议

MAX_SELECT 以严格大于更新，F64 相等保留首索引，正负零数值并列；MAX_VJP 返回所有 action 的完整梯度数组，非选中分支为零。一个实数真并列下的分支次梯度不代表所有方向导数，也不能由 F64 根相等推断精确实数真并列。

本 max 对 raw C0 root，源码 outside_fees_included=false。异质费用的净 action 最优必须另在调用方比较；不能先 raw max 再扣选中费用便声称净值全局最优。

main/protocol/json 已全文静读：有界 canonical ASCII JSON、F64 hex word、source/profile 编译 pin、连续 seq、已签发 handle、原请求 SHA、单次 VJP 消费与失败终止一致。MAX 的 m/risk/h 相同门与每 action conditioning/request 身份保留。EOF 未 QUIT、partial input hash/bytes 和 QUIT 后不再 drain 的范围均明确。

request SHA 不含协议 LF，原流文件 SHA 含原 LF；输出 flush 不等于 durable ACK。新协议不是旧 scalar ABI/HIA 注册，权限输出仍为 DENY_ALL。

## 编译执行器与固定测试

COMPILE_ONLY.py 全文静读。唯一子进程为固定 rustc 的版本查询、worker build、--test build；不执行产物、--help、--list 或 harness。无 Cargo/build.rs、网络安装或旧资格重放。

normal 固定 rog、240 s、1 CPU、1 GiB、nice 15；父 CPU hard 200，构建 child hard 90，继承边界合法。源码、发布/授权、解释器/rustc 实际身份、所选 cc/Rust host library 前后身份均有门。该 closure 不代表锁定全部 OS 动态库。

请求/START/终态/两流、失败前缀及全归档 SHA/CRC/EOF 完整保全；成功必须合并最终 receipt 和 normal，不能只看归档前的 RESULT。预算是上限，不是必完成保证。实际编译/ELF 身份仍待将来正常作业。

16 个 Rust test function 与 TEST_MATRIX 一一对应。固定计划为 88 成功 forward、17 成功 VJP、3 拒绝 seed 尝试；两风险×8 槽×2 步长共 32 FD 比较、64 扰动 forward。h 不变。所有这些都是源计数，非本次执行结果。

## 审阅记录

完整清单、bytes/SHA 和 103 项结果见 IDENTITY_CHECKS.json；结论和范围见 REVIEW.json。本审阅 helper 两次自身错误（check label 字段名冲突；OPERATOR_INSTRUCTIONS 扩展名误写）原输出保留；第三次通过。没有为此修改候选或追加数值资格。
