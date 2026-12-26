# 33 单元共同乘子的两 owner 等价条件

本实验只重放冻结缓存中的 q_i>0、有限 s_i 与 alpha>0。基础模型、原型、半径和实际候选不修改；两 owner 的系数只作诊断。

## 精确算术

令 F(a)=sum softplus(s_i-a_i)，E(a)=sum a_i²/(2q_i)，在 a_i>=0、F(a)<=alpha 下最小化 E。E 严格凸且强制，F 凸且连续；全部 a_i 足够大时 F<alpha，因此存在 Slater 点和唯一原变量最优解。若 F(0)<=alpha，最优为零；本固定实例的预声明 bracket 协议只接受 F(0)>alpha，失败时不改变算法。

当 F(0)>alpha，最优 lambda>0。固定 lambda 时，各内根满足

g_i(a)=a/q_i-lambda*sigmoid(s_i-a)=0。

g_i'(a)=1/q_i+lambda*p_i*(1-p_i)>0；g_i(0)<0、g_i(lambda*q_i)>0，所以根唯一且在 (0,lambda*q_i)。隐函数导数为

da_i/dlambda=p_i/[1/q_i+lambda*p_i*(1-p_i)]>0。

Phi(lambda)=sum softplus(s_i-a_i(lambda)) 连续且严格下降，从 Phi(0)>alpha 趋于 0，故唯一 lambda_star 满足 Phi(lambda_star)=alpha。共同乘子及各内根满足原问题 KKT，给出唯一系数解。

## 两 owner 与中央等价的条件

坐标分为不交且完备的 I_0、I_1。每个 owner 对同一 lambda 计算自己的内根及 Phi_o(lambda)。q/s 必须固定一致，每个单元贡献一次，同一轮 lambda 身份相同且不能混入旧结果；此时 Phi_0+Phi_1 正是中央 Phi。将多组 lambda 组成 batch 不改变每个查询的含义。相同内根规则及归约产生相同相邻不可行/可行端点，精确算术中收敛至同一唯一解。

这不是全模型训练等价证明：没有 backbone 更新、随训练变化的 q/s、跨 owner 隐藏状态依赖、异步梯度或物理网络模型训练步骤。

## 独立 local 预算一般严格次优

给 owner 预先分配 alpha_o、sum alpha_o=alpha 并分别要求 Phi_o<=alpha_o，会增加约束。局部最优值不小于全局最优；两者相同当且仅当唯一全局最优也满足该分配。

反例取 q_1=1、q_2=4、s_1=s_2=0、alpha=0.6，各分配 0.3。令 c=-log(exp(0.3)-1)>0，两局部最优均为 a_i=c。所需乘子 c/[q_i*sigmoid(-c)] 相差四倍，不能满足全局共同乘子 KKT，故严格次优。共同乘子协调边际能量和总损失，并不强制各 owner 消耗预定份额。

## 冻结有限算法与浮点范围

初始 lambda 区间 [0,1] 必须观察左不可行、右可行；失败不扩 bracket。内根固定 80 次二分；每轮 65 个等距点划出 64 段，共 8 轮，最后在可行高端作一次诊断查询。共 9 个逻辑通信轮、18 次 owner 进程；全部输入输出和失败保留。理想区间宽度 64^-8=2^-48，实际浮点宽度另验 <=1e-13。

稳定 softplus/sigmoid 使用纯 stdlib。各 owner 用 math.fsum 求局部和，协调端对两个数作 binary64 归约。中央使用相同分区、函数、内迭代和 8+1 调度。内二分总步数 33*80*(8*65+1)=1,375,440；网格批量用额外计算换更少通信轮，不能仅据此声称更快。

令 r_i=a_i/q_i-lambda*sigmoid(s_i-a_i)。定义 L=E+lambda*(F-alpha)。因为 Hessian(E+lambda*F)>=diag(1/q_i)，精确算术下

lower=E(a)+lambda*(F(a)-alpha)-0.5*sum q_i*r_i²

是弱对偶下界。实际复核原 loss、非负系数、原坐标能量、残差和该差距，并对照中央。实际是普通 binary64，未进行区间误差包围，不能把小残差视为精确实数证明。

## 成本与边界

worker 墙时/进程 CPU 包含输入验证、本地计算和输入写入，结束计时在最终序列化之前；解释器启动、工具调度、输出收集、回执持久化另外记录。H 请求/响应序列化字节不是加密传输线字节，工具往返不是纯网络 RTT。节点已有负载不同，本实验不作速度提升声明。

中央为对照持有整组小型 q/s，各 owner 接收自己的固定分片；没有数据隐私或安全聚合承诺。模型调用、自动微分、第三面板读取和实际候选替换均为零。
