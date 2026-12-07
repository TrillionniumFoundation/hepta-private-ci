# General binary64 ridge certificate：独立数学/源码审查

审查范围为当前实际读回的 certificate.rs、interval.rs、moments.rs、oracle.py、PROOF.zh-CN.md，以及 ORACLE_RESULT.json。未修改或重跑 root 实验；这里不重新宣称整个产品入口、fallback wrapper 或未审查文件已经集成。

## 结论

在私有 Moments 构造、正有限 binary64 lambda/scale、普通 IEEE binary64 渐进下溢且无 fast-math/FTZ 的前提下，未发现证书会不健全接受的数学或当前源码路径。证明对象是实际送入求解器的 rounded A/h；不是未舍入原始 ridge 目标。源码和文档已经明确这个区别。

B=(Gq/2^48+lambda I)/scale 是受控正半定数据 Gram 加正则后缩放的 SPD 矩阵，因此 K>=p*scale/lambda 足以包住 ||B^-1||inf。逐项包络实际 A 与 B 的误差 E 后，只要 alpha>=K||E||inf 且 alpha<1，A^-1 的 Neumann 界成立；A 不必在点表示中精确对称。计算 (1-alpha) 的下界并要求其严格为正是必要条件，代码已实现。

已核对的易错点：

- moments 每项数据积累绝对值<=2^62，i128 不溢出；q48 整数转浮点的 cast/back 比较远离 i128 饱和区。
- 除数2^48使用精确常量；在该整数域内的缩放既不溢出也不下溢，端点包含关系保持。
- K、逐行误差范数、alpha、逆范数使用上包络；1-alpha使用下包络。
- matrix_norm 同时保留真实行和/最大范数的上下界。条件数只用 norm.hi，relative residual分母只用 norm.lo。
- mul 的零特判只针对输入因子精确为0；非零乘积舍入到0仍向外拓宽，不会被错当精确0。
- weights/h/A 先拒绝nonfinite。区间或条件上界不有限时回退；inverseA上溢通过condition nonfinite拒绝。
- 只有 w和h同时逐项为精确实数0时采用0/0 residual约定；其它分母必须严格为正。
- relative*1e10之后再next_up并与1比较，保守地验证精确阈值1/10^10。

Moments::new 后尚未append的Gram=0也可能为 certify 提供合法SPD参考；数学证明仍成立。但这不代表原生有行数据契约已验证：native_inputs当前显式拒绝rows=0，正式入口应保留这一检查及来源绑定。

## 对精确 oracle 的审查

oracle.py 读取IEEE hex再转换Fraction，重建seed7原行、父代先验、整数Gram/RHS，核对actual rounded A/h的构造，随后以精确有理数检查 E、K、alpha、inverseA、norm上下界、condition与每列residual全部包络。没有使用数值逆矩阵来建立结论。

本次实际读回 ORACLE_RESULT.json 给出7份trace全部通过，总计14个输出列、488个残差分量。这是已记录的7实例检查；这里未另行运行第二个oracle，也不能把它扩大为1296案例或所有输入都被Fraction验证。1296有限bitwise对照和计时由root的独立运行记录另行支持，不能代替本定理前提或全输入等价证明。

## 实际读回文件身份

| 文件 | SHA256 |
|---|---|
| certificate.rs | e2f57f9c8ef009da28611d5a0aa2ade3ca17eddc9f757e25e4c23dd5025da8e4 |
| interval.rs | 28272c28f5079e41f4fcff85ea76583972cfde1ccf10c69648c15e478ef7ab81 |
| moments.rs | 1b76d2a77144d24d13e16795216cbc99611478e0427fa98ffcdf637cbe2d82ea |
| oracle.py | 3caf778b6c4fbbb8006652ff2fb0217c9820dc254d787ac42023b17aecb145b0 |
| PROOF.zh-CN.md | 81e8c11a6695f58dfd8d26c0f7da617b0ff4c4785ea610e335d80a5bcf5a2bb6 |
| ORACLE_RESULT.json | 16dc915fd09ecb49646d25f5c97395c15435d94dc90db9975865b8e1b7c036af |

读回目录：/Users/qianqi/hepta-numerics-5ff3/general-native/attempt01/。
本收据只绑定这些实际字节；Git发布/编译输入与此表的对应关系由root的source/run manifest继续绑定。

## 仍不能据此推出

这不是原始未舍入ridge解、Q24量化完全相同、全foundation-model训练、端到端用户轨迹收益、网络并发扩展或PoUW有效性的证明。原solver回退属于明确的新certificate profile策略；不能说新路径仍每次执行旧inverse-residual gate。源码/硬件/浮点模型的可靠性仍是前提。
