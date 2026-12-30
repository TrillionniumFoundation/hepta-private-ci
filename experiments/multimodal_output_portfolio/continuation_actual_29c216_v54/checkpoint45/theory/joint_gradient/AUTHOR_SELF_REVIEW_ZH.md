# 作者静态复核与未执行边界

本文件是作者源审，不是独立同行准入。未导入新数学模块，未调用原型、FD、reader、模型或 H；所有数值结果仍为空。

## 1. 纸面公式核对

对 normalized p 同时微分均值与方差，确认 dv 系数 q 与 dp 系数 g、raw-weight 归一化、softmax 零和及现金常数平移一致。β=0 的极限退为普通期望；p=0 只有可行单侧 tangent，无 0/0 公式。真实全支持盒用 βD<1，而不是假设未截断 G 全域单调。

对固定16原子，逐项核 B 和中心因子的乘积导数；系数冻结仍不能冻结 z=b−u。模态置换单独保留。份额同时作用于所有 drive，actor logit 余切由 α Jacobian 给出，不能代替 event-law 的概率 Jacobian。

费用的 γ 内/外位置、reset 系数1、共同 root成本一次、同一 owner 多条来边的求和均在完整链式法则中列明。当前 DS no-live、no-reverse 与 inherited quarter reverse 的真实缺口没有被可调用参考函数掩盖。

## 2. 原型两路径核对

第一实现使用 centered point variance、pairwise interval variance、q/g 逆向；第二实现使用 raw second moment 与 dm/dM2 的前向方向导数，不导入第一方任何模块，开方用整数二分而非 isqrt。两者共享的只有公开输入数学定义和规范 rationals，没有共享计算结果。

第二路径以 Popoviciu 界把原矩区间裁到 [0,D²/4]：由 E[(X−L)(U−X)]≥0 得 Var≤(m−L)(U−m)≤D²/4。所有 child 在同 K 的归纳已独立检查，空交集拒绝；不允许借此裁剪真实域外值。

第一种 q/g 的 interval 包含性由每个 child 的包含区间、pairwise variance 恒等式、正 S 除法和 βD<1 的统一 q 范围得到。各共享 seed 做 interval 加法，不因为同一参数出现多次而去重。反向器不接受未明示的 max 或 state VJP，以免把 total-data Jacobian 再加一次 physical 路径。

对均匀二阶界，重新展开 m''、M2''−2(m')²−2m m''，确认 R2 的 8P1DB1、4DB2、2B1²、2(P1D+B1)² 四项。中央差商余项来自整段导数 Lipschitz 积分，不是两端值差或单点 Hessian。整个参数盒的正概率/值盒先由 affine bounds 保证。参考 h 限 [1/16,1]；正文一般 h>0 的定理不受此原型子域限制。

## 3. 静态实现时修正的边界

- rational 统一限制为 12000 bits，以使每个最终规范十进制整数少于4096字，和独立解析器/Python 默认十进制转换预算一致；不允许一侧能写另一侧必拒的32768位输出。
- softmax 默认温度在函数体内构造，所有新模块无自身顶层函数调用。
- 第一/第二实现都固定 non-leaf offset Jacobian 为0，并拒绝正 net cost offset；不是暗中训练费用/退款。
- 明确 current DS 使用 initial G 而非 μ 平均，且现有 forward 不保留反向上下文。
- 明确 actor-only 且 ordinary evaluator 不读 actor 时，固定 W 不可能通过 ordinary J 严格增加门；只可作为新接口/策略资格，不能改写旧双门。

## 4. 尚未闭合

输入数学核、FD 和负例均未执行；reference 参数盒的计算性校验函数也未运行。源码中包含这项校验，但不能把“写了检查”记录为“检查已通过”。`STATIC_METADATA_REVIEW.json` 只含字节、AST、JSON形状/计数等元数据。

完整 runtime 外层/独立 whole-result saved reader 仍未实现。独立方向区间与逆向区间重叠只提供必要一致性，不能排除任意宽的伪梯度区间，因此不输出完整 approval。真实 400state/actor/encoder/tower/hardcodec 的 VJP 及误差是另一个明确的实施阶段。新 actual、root admission、same-target acceptance 全部 null。
