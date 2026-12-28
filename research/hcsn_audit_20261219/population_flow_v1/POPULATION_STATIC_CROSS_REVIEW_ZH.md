# Population probability flow：独立静态交叉审阅

## 结论与身份

已完整只读审阅核心、资格 driver、协议和执行控制器，并对照数学规格 Git blob `6489a510008f6c80a132e06690c19f2cca373d8f`。当前候选未发现阻止冻结的数学或保存流程问题。此结论是静态审阅，不是执行通过证据。

审阅者：weight_research。源码目录：`/dev/shm/hcsn-b963-population-flow-v1`。审阅期间四件文件身份不变；三个 Python 文件只做 AST 和内存编译。0 源码导入、0 科学函数调用、0 求解、0 源码修改、0 Git ref 更新。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| population_flow.py | 9640 | `4f31026e7e10cb112b900cc2115d46ad8307aec4cce5dfcb790fb566f0591841` |
| qualify_population_flow.py | 25708 | `4c71aec1b5a1022886e2f27ea6b90e59439756d8a339e0c8855cc5adb6e63bf4` |
| protocol.json | 4800 | `a9f293133c66a6ed0066d5d7100ad020cc419eba78326ee78b2f838ee4b54e04` |
| run_once.py | 4957 | `078dc64caa4d78efb947baebaae2a6179a961665eba94dd74df7f3245eeaa9db` |

## 独立核对的数学关系

1. 内部 downward rate 为 \(D/h^2+v/h\)，顶点为 \(2D/h^2+v/h\)，顶点 upward rate 为 0。内部与顶点的总退出率均由 \(\sigma^2/h^2+v_{\max}/h\) 控制，故声明的统一 CFL 与 Neumann ghost 顶点一致。
2. active 首格缺失的流恰为保存事件；同一事件进入 queue 末槽，queue 首槽释放到归一化 reset 分布。两块质量收支分别为 \(-e+q_0\) 与 \(e-q_0\)，精确算术下相抵。实际浮点质量误差保留为结果，不能写成逐位恒等。
3. 事件记在 \(t_{n+1}\)，队列释放在 \(t_{n+R+1}\)，两者相隔 \(R\Delta t\)。R=1 和 R>1 的控制均符合此规则；释放质量从下一步参与流动。零 rate 的孤立队列控制被明确标为子核，不冒充完整模型。
4. reverse 使用 \(\zeta_n=\bar q_{n+1,R-1}+\bar e_n\)，所以吸收、队列移动与 reset 路径均保留。downward-rate 伴随为 \(\Delta t\,p_i(\bar x_{\rm destination}-\bar p_i)\)，再连接两个权重和输入导数。总质量终端损失的伴随为全 1，rate/weight/input 梯度应为 0；协议包含该控制。
5. 两步长 FD 固定网格、队列长度、外生输入基点和初始状态。权重扰动使用保存的实际标量差；向量方向使用声明的 nominal \(2h\)，该浮点语义已经保存。R=1 的队列方向通过累加正确抵消。
6. 常系数有限链均值满足顶点 \(d_M\Delta_M=1\) 和内部 \(d\Delta_i-u\Delta_{i+1}=1\)；driver 的闭式与之吻合。反射 Brownian 均值满足 \(Dt''-vt'=-1,\ t(0)=0,\ t'(L)=0\)。两个线性系统、occupation 与 mean 对偶、增广转移的列和以及 \(\nu=[R\Delta t+\mathbb E\tau]^{-1}\) 的平稳构造一致。
7. 顶端二次测试函数给出离散值 \(2D+vh\)，连续主项为 \(2D\)。三个预设网格仅报告差异与观察阶数，没有据此宣布联合连续梯度收敛。

## 资格完整性与记账

独立手算显式调用次数为 forward 41、reverse 4、step 9、checked/features/coefficients/generator 各 3、linear_solve 6，与 driver 的最终计数门相同。输入先保存，输出、全部 FD 轨迹和伴随用不可变分片保存；预期拒绝和未预期异常均保留。各段失败不会被替换成静默成功，计数不足会导致总门失败。

控制器采用 create-only 执行目录与结果目录、执行前后源身份、一次子进程、无重试、超时终止及非零状态传播。线程字段只记录环境请求，不冒称已核实原生 BLAS 线程数或 CPU affinity。科学调用计时与 I/O 分开；目标算术、检查和框架工作进入明确的 unclassified 时间。

## 适用范围

这是固定外生输入、固定离散拓扑下的有限概率质量模型。C/P 是固定设计特征，尚未重新证明为新漂移过程的最优价值或真实风险。概率质量守恒、正性和离散 FD 通过均不等于连续梯度收敛。

本次不覆盖移动边界、内生状态反馈、对网格/扩散/queue length/reset 的梯度、半直线精确性、训练速度或能耗优势。后续加入状态反馈时必须补上所有 \((\partial T/\partial I)x\,(\partial I/\partial x)\) 项，不能继续把状态 Jacobian 当作列随机转移矩阵。

