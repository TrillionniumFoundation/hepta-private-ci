# 两份原语的独立静态审阅

审阅者 ndu_theory。范围：完整源码/数学静审；没有 import、求根、Fraction 案例计算、模型或参数更新。

## 固定字节和实际读取

- joint_interval_primitives.py：195 行、7630 B，SHA256 b8db19f90bbbeaab0604efba99e4361f642c4463e98a25d1f91d655abe9c1514。
- 其 PROOF_AND_SCOPE_ZH.md：62 行、5062 B，SHA256 2e1a9a45f92e65edf84adc6407574c1aa84eb169d5d4fa642ea0308a057c0068。
- 原 interval_math.py：241 行、7826 B，SHA256 d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d；V3 原字节不变。
- joint_global_bounds.py：157 行、5698 B，SHA256 8aeabba2065eaeee962fb42e8ea3d68aeb51f98e37daa3f2823d6c58208c0e9c。
- 其 PROOF_AND_SCOPE_ZH.md：45 行、3630 B，SHA256 4a8d1a4b8b4adc5e508ee38092e52eed04db63cc5c2a1364e9db2e812de4281a。
- 实际只读 e6af4d 读完首源码后因说明文件位于父目录而 exit1；17d3f3/cf5fdf/85cefb 修正路径完成，均 exit0；e61f89 完整读后一组，exit0。首次路径错误未执行或改候选。

## 区间与 Jet：PASS，未见确定错误

isqrt 的上下端缩放正确；square 跨零取下端零；tanh/sigmoid 用正分母区间和原 exp 余项构造，没有用 host transcendental 作为界。
固定输入根位于 mean±h(|α|+|β|+|c|)，F_y≥m 在全实线成立。残差[L,U]给左半径 max(U,0)/m、右半径 max(−L,0)/m，向外取整并取旧包围交集，覆盖所有 child 区间允许的根。残差严格正/负时排除方向正确。
Jet 包含 p→sqrt(p(1−p)/h)→z、两个 continuation、encoder 状态和三个 driver 坐标的全部一阶链；α·dy 项正确移入分母。h 是固定常量，不声称 h 参数化导数。
192 次、停滞失败、120/112/104 位固定宽度和再次正分母门均保留。区间依赖可造成保守失败；成功包含不等于整盒均能在固定预算内通过，现说明已明确。

## 全图界：PASS，未见确定错误

r/W/ell/T 与独立六 slot 推导一致；p/child 的均值混合项±1、p 的噪声尺度二阶项、β/child及β/p项、α经隐式输出产生的C项均保留。
乘积的2BxBy、平方与tanh/sigmoid复合符合共同七维欧氏范数。sigmoid二阶≤1/(6√3)<1/10，源码所取1/10有效。全部36个有序C_ij B_i B_j均计入，不要求共享参数独立。
输出按实际child范围加偏移，没有裁剪进声明盒；超出下一节点输入域明确拒绝。variable即使半径0仍按原参数给B=1，是完整七维界的保守语义；主四维mask使用七维L仍有效。

## caller 的剩余责任

固定策略梯度与最优值区间分开；核同一参数域、原三case、真实θ′差、driver逐字冻结、费用及失败原件。此静审不覆盖尚未审阅的history graph/step driver或实际外层终态，也不是数值资格通过。
两个原目录及所有旧源均未修改。
