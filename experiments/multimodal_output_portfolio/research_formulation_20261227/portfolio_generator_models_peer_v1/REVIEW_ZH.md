# 两类生成元、HJB 与 KKT 的独立静态审阅

所读两份文件中未发现确定的数学或范围阻断。审阅只覆盖 `ALLOCATION_MODELS_ZH.md` 与 `exact_model_checks.py`，没有导入或执行该脚本，没有调用模型、native、codec、评分或目标数据。这里的结论是对明示模型和推导的审阅，不是新实验结果。原文件逐字副本和 SHA-256 见 `INDEPENDENT_SOURCE_REVIEW.json`。

## 1. 时间分配必须平均生成元的协方差

对于单模态扩散，二阶生成元为

\[
\mathcal L_m V=b_m\cdot\nabla V+\tfrac12\operatorname{tr}(\Sigma_m\Sigma_m^\top D^2V).
\]

因此 relaxed generator 的协方差是 \(\sum_m\alpha_m\Sigma_m\Sigma_m^\top\)。先平均载荷再平方会额外引入 \(\alpha_m\alpha_n\) 交叉项，描述的是另一受控过程。稿中的一维 \(+1,-1\) 各半反例准确：前一种方差率为 1，后一种为 0。

固定公共噪声空间里的分块载荷 \([\sqrt{\alpha_1}\Sigma_1,\ldots,\sqrt{\alpha_M}\Sigma_M]\) 给出所需协方差。二次 driver 的 \(\|Z\|^2=\nabla V^\top a_\alpha\nabla V\)，所以这一项不依赖上述协方差的等价正交表示。一般依赖 Z 方向的效用不自动享有这种不变性；稿中已保留该边界。

## 2. HJB 的符号与模型 A 的边界解

由 Itô 公式和 \(dY=-f\,dt+Z^\top dW\)，在光滑 Markov 情形有 \(V_t+\mathcal L^\alpha V+f=0\)。代入稿中示范 driver 后，\(-\beta V\) 和 \(-\gamma\nabla V^\top a_\alpha\nabla V/2\) 的符号均正确。漂移、协方差和运行效用都仿射依赖 \(\alpha\) 时，Hamiltonian 是 simplex 上的线性函数。

该线性问题至少有一个顶点最优解；仅在并列最大系数间可以保有非唯一混合解。探索下限表述还隐含可行性条件 \(\epsilon_m\ge0\) 和 \(\sum_m\epsilon_m\le1\)。和为 1 时可行集只有一个点；大于 1 时问题不可行。这个必要域条件是可在后续协议中明写的说明，不构成当前推导阻断。

这里的 HJB 仍需要受控过程、BSDE、可测 admissible 控制、动态规划和相应正则性条件。有限离散 actuator、固定最小 block 和硬 codec 的跳变并没有因此得到连续极限。原稿对此已有明确限制。

## 3. 同时配置模型与 KKT

若物理模型确实采用 \(\Sigma(\alpha)=\sum_m\alpha_m\Sigma_m\)，则协方差为全部 \(\alpha_m\alpha_n\Sigma_m\Sigma_n^\top\) 之和。独立通道可放到不同的公共 Brownian 列，此时仍出现 \(\alpha_m^2\) 方差，而非模型 A 的 \(\alpha_m\) 方差。资源到载荷的线性映射是新增的动力学假设，不能由路由概率推出。

令 \(G=D^2V-\gamma\nabla V\nabla V^\top\)。由 G 对称和迹的转置恒等式，\(C_{mn}=\operatorname{tr}(\Sigma_m\Sigma_n^\top G)=C_{nm}\)。因此 \(l^\top\alpha+\alpha^\top C\alpha/2\) 的梯度是 \(l+C\alpha\)。只要求 C 在 simplex 切空间 \(\mathbf1^\top d=0\) 上负定，就足以给出该仿射域上的严格凹性和唯一最优。

最大化的 KKT 不等式方向正确：正坐标上的边际值等于共同乘子；零坐标上的值不超过该乘子。否则可从某正坐标向零坐标移入微小质量而提高目标。半负定可能保留多个解；非凹情况下满足 KKT 并不保证全局最大。

## 4. 两通道示例与脚本口径

逐项展开得到

\[
H(x)=-\frac35+\frac{11}{5}x-2x^2,
\quad x_*=\frac{11}{20},
\quad H(x_*)=\frac1{200}.
\]

两坐标边际值均为 \(-1/2\)，且对每个实数 x 都有 \(H(x_*)-H(x)=2(x-11/20)^2\)。这给出全局最优性。对应时间分配模型的目标为 \(-3/5+x/5\)，其 \([0,1]\) 上最优点为 1、最优值为 \(-2/5\)。两个结论来自不同生成元，彼此不冲突。

脚本是明确的二次有理函数。由 0、1、−1 的值恢复二次系数并核对配方系数，在此函数形式下足以核对全局恒等式；201 点网格只是附加检查。本同行静审手工计数为 5 个初始检查、402 个网格检查、2 个系数检查，共 **409 个计划检查**。未运行它们，也未读取或追认任何既有 RESULT 为本审新执行。

## 5. 接入当前项目的边界

当前 native 的 tanh²/cubic C0 不是本稿的二次示范 driver，不能借此更换效用标尺。四离散动作首先闭合有限动作、可见信息、局部输出采纳、真实费用和条件创新律；要实现同时配置模型，还必须让真实共享动力学依赖连续投入，并明示联合载荷与交叉协方差。固定四头全执行、四个 softmax 概率或两个旧 refine 动作都不等价于这个模型。

本审没有覆盖正在编写的四模态 actuator，没有接受新收益、总体泛化或完整连续控制收敛，也没有重新核验文末背景论文的内容。数学结论以两份所读源内明示公式为依据。
