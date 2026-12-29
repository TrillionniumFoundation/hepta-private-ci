# 独立 H 逆的近零括区修复与两次 H5 补充资格

## 原失败与范围

原一次资格的 RESULT 为 8ec5e9dacab5e4900384bea66ebab9e655803e6d，48472 B，SHA256 94283ba2ff7f8f2e45939f0c4da199a256c6864d8e074c90d59bfd4e60cd44d9。原件 complete=true、passed=false；6 个 AFW 均 ObservedGapAccepted，9 个 case 完成，242 个检查中 240 通过。两项失败都是 H5 的 slsqp_complete，原 Brent 报端点不同号条件不成立。原失败永久保留，不把本补充结果改写回旧 RESULT。

本修复只改变独立 Oracle.root 的数值求逆及诊断，不改变 candidate、完整20维目标/梯度、概率、价格、SLSQP 约束、两初值、容差、maxiter 或每次384次目标上限。补充入口只执行原 H5 的两个指定 SLSQP 比较；0 AFW、0有限差分、0阈值重算、0模型/训练。

## 宽括区的实数证明

记 H(v)=a v+b log cosh(v)，a>b>=0，c=a-b>0。由 0<=log cosh(v)<=|v|，H 严格增，H(0)=0，且 H 与 v 同号、|H(v)|>=c|v|。

rhs=r 非零时，固定 F=max(|r|,2|r|/c)，far=sign(r)F。于是 |H(far)|>=2|r|。若 r>0，H(0)-r=-r<0，H(far)-r>=r>0；若 r<0，H(far)-r<=-|r|<0，H(0)-r=|r|>0。零与 far 因此构成有解析符号余量的括区。此规则一次生成，不依靠失败后的扩张、重试或改容差。

rhs=0 直接返回0；b=0 的真实逆为 rhs/a，浮点实现仍明确是一次舍入的线性解。浮点 far 必须有限非零，两端实际 residual 必须有限且按比较符号满足下端<0<上端，不能用乘积判号以免下溢。若观察符号不满足，保留该失败及已有计数，不继续扩区。实数括区证明不自动把普通 F64 residual 变成区间证书。

## 近零 log cosh

在预定 |v|<=20 区间使用恒等式 log cosh(v)=log1p(2*sinh(v/2)^2)。它避免 logaddexp(v,-v)-log(2) 在近零值的相减抵消，且本区间 sinh 不溢出。外区继续独立参考原 logaddexp 形式。极小 v 的平方可能舍入为0；这是已声明 F64 求值的一部分，不宣称精确实数或严格包围。

独立性指独立编写的完整20维 NumPy 目标与 pairwise variance、SciPy Brent 求逆和 SLSQP 优化。此修复不调用 candidate implicit_root/logcosh，也不使用 AFW reduction 作参考。使用同一个正确数学恒等式不把两种求根算法变成同一次执行。

## 原数值限制不变

Brent 保留 xtol=1e-14、rtol=4*eps、maxiter=96，单次 residual 实际求值仍最多100。新两端预检也计入100；Brent 自己的端点请求通过同一 residual 入口计数，不免计。当前根的所有已有 residual 查询在异常 diagnostics 中保留；源不吞异常或重算失败值。

小于绝对 xtol 的根可能以端点0返回，这符合原浮点位置容差，不声称返回了非零精确根。两次 SLSQP 仍分别以原零策略和原固定 interior 策略开始，完整20维目标调用各最多384、maxiter=100、ftol=1e-13。保存其独立 wall 仅作运行账，不作为接受门或硬件基准。

## 接受条件与历史

只沿用原 H5 每个 start 的 complete、optimizer_success、可行性、完整629顶点支撑残差及与已保存 candidate 值的比较门。原 candidate 完整策略/值/梯度从精确 pin 的原件读取，不重新求解或评估。原有240项通过和两项失败都不删除；新结果是有版本的参考修复补充，不能声称旧一次运行已全通过。

本稿及源码当前为 SOURCE_ONLY。未导入候选/NumPy/SciPy，未执行求根、优化、测试、模型、H 或普通 ref 写入。语法解析及已保存文本/计数核对另列为非科学检查。
