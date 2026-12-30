# 同一有限 law 的全局 NDU 梯度：两遍前向与分块反传

状态：SOURCE ONLY，源码及理论待独审；没有执行新模型、标量根、反传或训练。实现范围为原已资格 CPU FP64 核的 1–64 个原子、固定 logits/rate/profile。一组 law 的继续值可以分块计算，但其 NDU 只计算一次。

## 1. 先明确“全局”的对象

固定有序原子集合 I={1,...,N}、概率 p_i>0、sum p_i=1。每个继续值 \(Y_i(\theta)\in[-M,0]\) 由同一个已冻结版本的模型、原子输入和明确随机轨迹计算。固定 rate r、profile \(\Delta,\rho,\lambda,\beta,M\)，保持原单调域及不变域条件。定义
\[
\mu=\sum_i p_iY_i,\quad
v=\sum_i p_i(Y_i-\mu)^2,\quad s=\sqrt{1+v/\Delta},
\]
\[
H(U)=\mu-\beta\Delta(s-1)+\Delta r,\qquad
D=H'(U)=1+\Delta\rho+\Delta\lambda\tanh U.
\tag{1}
\]
这里“全局”只表示同一个事先声明的有限联合 law，不表示四个独立任务可直接拼成共同语义，也不表示有限训练样本等于真实总体。

在动态规划中，每个状态与动作的条件后继 law 应各自有明确身份。跨不相干状态混合训练样本，会改变目标；即使数值运算正确，也不是原条件 Bellman 备份。选择使用跨任务训练分布作为另一个整体风险目标时，必须明确重新定义它。

## 2. 小批 NDU 的平均通常不是式 (1)

取 N=2、p_i=1/2、Y_1=-1、Y_2=0、lambda=0、0<beta≤1、M=1、r=0。分别对两个 singleton 计算 NDU 再取平均，方差项都为 0，得到
\[
U_{\rm batch}=-\frac{1}{2(1+\Delta\rho)}.
\]
同一两原子 law 的真实整体值是
\[
U_{\rm global}=
 \frac{-1/2-\beta\Delta(\sqrt{1+1/(4\Delta)}-1)}
      {1+\Delta\rho}<U_{\rm batch}.
\tag{2}
\]
这不是求解器容差造成的差别，而是条件方差和目标函数已变。一般还存在 H^{-1} 的非线性，不能用“平均多个 U”替代“对完整 law 求一个 U”。

因此分块训练需要让所有块共享同一个整体 \(\mu,v,U\)，而不是让每块各自求 U 后直接累积。若优化的本来就是预定义的 batch-risk 期望，则可以逐 batch 求值，但其目标名称和语义应保持准确。

## 3. 精确的一阶分块公式

假定全部 \(Y_i\) 在当前参数点可微，p、r及profile与theta无关。原一阶隐式公式给
\[
\alpha_i=\frac{p_i}{D}
 \left(1-\frac{\beta(Y_i-\mu)}s\right),\qquad
\nabla_\theta U=\sum_i\alpha_i\nabla_\theta Y_i.
\tag{3}
\]
在 beta*M≤1、Y_i∈[-M,0] 下 alpha_i≥0，而且
\[
\sum_i\alpha_i=1/D\le C,\quad
C=[1+\Delta(\rho-\lambda)]^{-1}.
\tag{4}
\]
证明：对式 (1) 隐式微分，\(dv=2\sum_i p_i(Y_i-\mu)dY_i\)，因为中心偏差的加权和为0。代入平方根导数即可得到 (3)。对 alpha 求和给 (4)，非负性来自 s≥1 及 Y_i-mu≤M。

对任意有序不交分块 \(I_1,\ldots,I_K\) 完整覆盖 I，定义局部 surrogate
\[
L_k(\theta;\theta_0)
 =\sum_{i\in I_k}\alpha_i(\theta_0)\,Y_i(\theta).
\]
把 alpha 视为当前参数点的固定 cotangent，就有
\[
\sum_k\nabla_\theta L_k(\theta_0;\theta_0)
 =\nabla_\theta U(\theta_0).
\tag{5}
\]
不应在这里再次对 alpha 求导：该 surrogate 只提供式 (3) 的一次向量–Jacobian 乘积，不声称它在整个参数空间与 U 相同，也不提供二阶导数。

若 logits、rate或profile依赖theta，式 (3) 还缺少相应路径；当前模块明确只支持这些对象固定的情况。学习输出选择概率时应接回已证明的 logit/概率项，不能先 detach 再宣称全导数。

## 4. 两遍执行合同

第一遍以冻结参数 \(\theta_0\) 和固定输入/轨迹，在不保留模型计算图的条件下依次得到各块继续值；按完整原子顺序收集 Y。随后原已资格核只对完整 Y 求一次 U，并以一次原隐式 backward 得到 alpha。

第二遍用相同的模型版本、相同分块、输入顺序和随机轨迹重新计算各块。每块的 Y 必须与第一遍对应标量逐字一致，才能构造式 (5) 的 surrogate。对该块执行真实一阶反传，累积参数梯度，释放该块图，再进入下一块。全部块覆盖完成、实际反向完成和状态身份一致后，外层训练器才可考虑更新参数；本模块本身不执行更新。

必须冻结的是实际对象，而不是仅保存一个叫 generation 的字符串：参数及buffer字节、模型模式、源码、输入、mask、seed/噪声轨迹和影响forward的状态都属于合同。BatchNorm的运行统计变化、按grad-mode改变forward的程序、共享批间状态或重新抽样都会改变正在微分的函数。每块样本分离与重放确定性需由具体模型证明或资格验证。

即便重放 Y 的数值相同，也不足以独自保证 Jacobian 相同。例如在theta=0，
\(f(\theta)=-1+\theta\) 与 \(g(\theta)=-1-\theta\) 都输出 -1，导数却相反。因此逐字值检查必须与真实模型/输入/状态身份检查一起使用；它不能代替后者。

## 5. 源码接口

**finite_law_cotangents.py** 仅提供三个有限职责：

- **build_cotangents** 接收不带模型图的完整 Y、固定 logits/rate、原 Profile/Trace，调用原 ndu_backup 一次与原标量 backward 一次。冻结 Y/logits/rate/U/alpha 的独立副本及内容身份。
- **chunk_surrogate** 检查实际generation标记、精确有序原子区间和逐字重放值，然后返回该块的加权标量及覆盖描述。返回标量仍连接当前模型图，alpha保持常量。
- **verify_partition** 检查块顺序、无重叠/无遗漏和对应内容身份。它只证明标量law被完整覆盖；返回字段明确不声称模型backward已完成，也不授予optimizer或owner采用权限。

原核精确依赖为 **qualified_implicit_ndu.py** 6398 B，SHA256为74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535。继承 CPU FP64、N∈[1,64]、logits绝对值≤32、profile范围和固定80次二分；分块不改变64原子上界。源码仍未执行，原核资格不自动成为新组合模块的实际资格。

内容摘要用于检测意外变化。这个Python可信进程内接口不是任意恶意Python代码的隔离边界，也不自行控制异步写入、owner持久状态或硬件限额。具体资格应使用真实模型绑定和原有外层监督。

## 6. 梯度误差不能从值误差单独得到

在相同原子上，记真实Jacobian为J_i、实际重放为tilde J_i、计算权重为hat alpha_i。对任意选定参数范数，若
\[
\|J_i\|\le B_J,\quad \|\widetilde J_i-J_i\|\le\varepsilon_J,
\quad\|\widehat\alpha-\alpha\|_1\le\varepsilon_\alpha,
\]
则三角不等式给
\[
\left\|\sum_i\widehat\alpha_i\widetilde J_i-
             \sum_i\alpha_iJ_i\right\|
 \le B_J\varepsilon_\alpha+
      \|\widehat\alpha\|_1\varepsilon_J.
\tag{6}
\]
精确权重时第二项至多C*epsilon_J。若浮点梯度累加还有已建立的误差tau_sum，则另加该项。式 (6) 的常数必须另有依据；程序的isclose/残差诊断并不建立这些统一上界。

原core输出alpha的浮点诊断包括有限性、非负性和质量sum alpha≈1/D，仍沿atol2e-12、rtol2e-10。这些只检查本次数值，不能替代真实函数的一阶误差证明，也不能将较大参数更新的实际效果预先记为正值。

## 7. 激活内存与完整费用

在块大小上界n、网络参数量P、单块图占用A(n)下，如果外层程序依上述方式逐块释放图，所需模型激活内存为O(A(n))，而非同时保留全N原子的模型图。另有参数/累积梯度O(P)、Y/logits/alpha等O(N)，以及运行时分配器、原始输入、保存证据、缓存和监督器开销；必须分别记录。

代价是两遍完整模型forward。旧的一个完整batch的推理MAC或墙钟不能直接作为本方法的总成本。标量核、根backward、各块模型backward、输入重放、身份检查和私有结果保存同样计入实际执行。HIA若实现此流程，可以显式安排固定buf和块生命周期，但具体原生性能必须有实际后端执行，Python参考源不提供该结论。

## 8. 与原内容证据连接的最小实际资格

后继资格先复用现有image/speech各四条固定训练样本与原checkpoint，以同一模态内部的[0,1]、[2,3]两个块运行。每模态两遍各两块，共四个模型forward；两模态合八个。每模态一个整体标量forward/backward，再对第二遍两个块各做一次真实模型backward，总计两个scalar forward、两个scalar backward、四个model backward、零优化器更新。

第一遍/第二遍采用同一块形状以检验确定重放。新整体U、继续值和完整模型梯度与既有28-forward实际阶段中保存的完整batch结果比较。完整batch与小块GEMM布局可能不同，跨布局比较按预声明数值门，不能冒称逐字相同；同布局的两遍重放仍要求逐字一致。

仅由现有原模型Linear结构计算，预期新forward dense MAC为
\(8(312832+925696)=9908224\)，block events为1472。它们是待由真实hooks核对的预算，不是已测数据。原图/语音的真实内容、原参数、两个batch各自的law、NDU单位、global RNG和旧结果全部保持；新入口必须绑定既有实际Tensor身份并保留失败。

这项资格用于确认同一个有限law在分块后仍得到原整体一阶目标，不提供新泛化、共同语义对齐、最优动态策略或模型训练质量的结论。扩大到更多原子、学习概率、跨步参数更新或事件切换时，应分别建立新的条件与资格。
