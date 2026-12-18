# 聚合 renewal 算子的一阶反向与资格边界

本文件推导 manual.py / torch_bridge.py 的新反向。研究对象是旧 renewal_transport.py 的**未作 cusp 修正的固定求积映射**。源码冻结时尚未执行本目录的正式 VJP 面板；之后结果必须另存，不用旧资格代替新验证。

## 1. 固定坐标与输出

令时间间隔为 \(h\)，不应期为 \(r=dh\)，且 \(d\ge1\) 固定。空间节点 \(y_k\)、求积权重 \(w_k\)、截断位置也固定。可微物理输入为全部边界节点 \(b_0,\ldots,b_N\)、两个独立的正相对距离 \(x_0,x_r\)、漂移 \(\mu\) 和扩散 \(\sigma>0\)。

\[
a_n=\mu-(b_{n+1}-b_n)/h.
\]

这里 \(x_0\) 不是在接口内部自动计算的 \(A_0-b_0\)。调用方若使用绝对初始位置，需要在外层显式加上该链。

\(p_n\) 是时点 \(t_n\) 的聚合存活密度，**不含恰在该时刻释放的原子**。完整历史保存至 \(p_N\)，但桥只输出强度 \(J\) 与固定梯形计数。\(p_N\) 既无上游梯度，也不等于旧实现的 active_mass 诊断。

## 2. 正向与释放索引

以 \(K_n(x,y)\) 为固定段吸收核，\(f_n(x)\) 为该段末端的首次触达密度。写 \(f_g=f_n(y_k)\)、\(f_r=f_n(x_r)\)、\(f_0=f_n(x_0)\)，\(k_r=K_n(x_r,y_k)\)、\(k_0=K_n(x_0,y_k)\)。

\[
p_0=0,\quad J_0=0,\quad m_n=p_n\odot w,
\qquad e_n=\begin{cases}hJ_{n-d},&n\ge d,\\0,&n<d.\end{cases}
\]

\[
J_{n+1}=m_n\cdot f_g+e_nf_r+\mathbf1_{n=0}f_0,
\qquad p_{n+1}=m_nK_n+e_nk_r+\mathbf1_{n=0}k_0.
\]

\(J_0=0\) 固定，所以首个可能非零释放量为 \(e_{d+1}=hJ_1\)，首次影响 \(J_{d+2}\)。\(n=0\) 仅有初始原子。聚合由线性传播与有限求和换序得到，在新旧守卫同时接受的范围内，与旧求积的 \(J\) / 梯形计数实数代数等价；浮点求和顺序可以不同。

## 3. 反向递推

目标函数为
\[
L=u^\top J+\eta\sum_{i=0}^N c_iJ_i,
\qquad c_0=c_N=h/2,\quad c_i=h\ (0<i<N).
\]

初始化 \(\bar J=u+\eta c\)、\(\bar p_N=0\)，按 \(n=N-1,\ldots,0\) 逆序处理。设 \(\lambda=\bar J_{n+1}\)，则

\[
\bar m_n=\lambda f_g+\bar p_{n+1}K_n^\top,
\quad \bar p_n=\bar m_n\odot w,
\quad \bar e_n=\lambda f_r+\bar p_{n+1}\cdot k_r.
\]

若 \(n-d\ge1\)，必须累加
\[
\bar J_{n-d}\mathrel{+}=h\bar e_n.
\]
\(n-d=0\) 的目的地是固定常量 \(J_0\)，不产生物理梯度。即使某次释放值因输入或浮点下溢为零，历史 \(J\) 的反向链也不能仅凭释放值为零而跳过。

对段参数 \(\theta=a_n\) 或 \(\sigma\)，局部贡献为
\[
\bar\theta\mathrel{+}=
\lambda(m_n\cdot f_{g,\theta}+e_nf_{r,\theta}+\mathbf1_{n=0}f_{0,\theta})
+(m_nK_{n,\theta})\cdot\bar p_{n+1}
+e_nk_{r,\theta}\cdot\bar p_{n+1}
+\mathbf1_{n=0}k_{0,\theta}\cdot\bar p_{n+1}.
\]

两个距离仅作用于各自的原子：
\[
\bar x_r\mathrel{+}=e_n(\lambda f_{r,x}+\bar p_{n+1}\cdot k_{r,x}),
\qquad
\bar x_0\mathrel{+}=\mathbf1_{n=0}(\lambda f_{0,x}+\bar p_{n+1}\cdot k_{0,x}).
\]

代码复用旧 renewal_vjp.manual 的解析段偏导，不复制 cohort 递推；不保存一个完整的 \(\bar K\) 外积，而计算 \((m_nK_{n,\theta})\cdot\bar p_{n+1}\)。每段矩阵偏导用完即释放，避免重算下一段时仍持有上一段的矩阵。

最后由相邻边界差得到
\[
\bar b_n\mathrel{+}=\bar a_n/h,\qquad
\bar b_{n+1}\mathrel{-}=\bar a_n/h,\qquad
\bar\mu=\sum_n\bar a_n.
\]

直接可查的恒等式为 \(\sum_i\bar b_i=0\) 与 \(\bar\mu+\sum_i t_i\bar b_i=0\)。无重置窗口的 \(\bar x_r=0\)。纯 \(J_0\) 上游的全部物理梯度为零。

## 4. 数组、计算与接口限制

新反向保留一份 \((N+1)\times M\) 密度历史、若干长度 \(N\) 或 \(M\) 的向量和局部 \(M\times M\) 核及偏导，总命名数组量级为 \(O(NM+M^2)\)。这是把旧 **VJP 重放后保存的** \(O(N^2M)\) cohort masses 改成聚合历史；旧正向的存活密度工作区本来是 \(O(NM)\)，此外还有 \(O(N^2)\) 通量/命中表，不能把旧正向误写成 \(O(N^2M)\) 存储。

稠密直接核乘法下，聚合每段使用向量乘矩阵，整窗为 \(O(NM^2)\) 算术；旧实现逐段推进越来越多 cohort 的主项为 \(O(N^2M^2)\)。这是算法量级，尚不构成测得的速度优势。库开销、求积守卫、数据大小与硬件都影响实测。

AggregateProfile 的预算是
\[
8\big[(N+1)M+16M^2+32M+16(N+1)\big]\text{ bytes},
\]
在配置构造时检查。它覆盖所声明的 tape 与局部数组额度，不是进程 RSS、BLAS 工作区或 Python/Torch 对象的硬上界。一次 VJP 不再次重放 cohort；但 Torch 每次新正向仍重新创建完整窗口的 tape。

桥为单路径、CPU、FP64、一阶接口。save_for_backward 触发输入版本检查，once_differentiable 拒绝二阶请求。配置、网格、守卫决定均不训练。有限求积的梯度须在接受域内部解释；这不是连续时间极限梯度，也不是全部极端参数域的稳定性证明。

新面板固定两个路径、两个目标、全部 13 坐标与两个步长；同时比较旧 VJP、有限差分和新 Torch 桥，保留失败。共享旧段偏导使新旧梯度对照不完全独立，因此还需对新正向做有限差分。资格不继承 cusp 修正、跨窗状态、终态输出、生产网络或全模态训练的结论。
