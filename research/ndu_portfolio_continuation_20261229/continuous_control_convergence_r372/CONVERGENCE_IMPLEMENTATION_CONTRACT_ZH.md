# 周期 NDU 收敛定理的实现接合合同 v1

状态：SOURCE_ONLY / 无新科学执行。本文与 FINITE_PERIODIC_NDU_CONVERGENCE_ZH.md 一起使用；它列出足以应用该条件证明的接口，不宣称现有 native、HIA 或训练数据已经满足。

## 1. 模型身份

固定对象须包含：

- 周期空间维数d、噪声维数m、固定物理终点T>0；
- 同一非空紧致动作集A及每层采用的有限动作列表或精确sup合同；
- 有界连续b、sigma、r，b/sigma一致空间Lipschitz常数，r连续模；
- 连续STOP G、终端g=G(T)、G0和R0的全域可靠界；
- 固定beta>=0、rho>=|lambda|及h_Delta(u)=u+Delta[rho u+lambda logcosh u]；
- theta固定、完整joint law和context聚合目标固定。

模型身份不得由仅包含访问点的日志替代。时刻、状态和动作可以改变概率；待求价值数组不能隐式改变概率、位移或动作集合。

## 2. 网格序列合同

每个序列成员记录N、Delta=T/N、空间网格及h。极限是N趋无穷、h趋零，固定T不变。

插值须线性、正权、和1、局部半径<=Ch。对光滑测试的误差为o(Delta)；多线性插值可用h^2=o(Delta)。这一解析一致性证明不充当机器插值误差证书。

每个状态/动作保存有限噪声分支p_l、eta_l，概率非负且和1。先求各分支Y_l=I_hU(x+eta_l)，再以p计算方差。禁止展开插值权重后沿用原p_min。

核需有全状态/动作一致的最大跳长趋零、一阶和二阶矩o(Delta)余项及Taylor余项o(Delta)。稠密动作网格只负责光滑测试的一步sup误差o(Delta)；实际动作求解误差独立计入。

## 3. 两条合法算子路线

路线A：

- 明列K0=G0+TR0、严格K>K0和2beta K<=1；
- 每个Y_l先经P_K；不能仅在调试时剪裁；
- 全局扩展用于monotonicity，实际值域归纳和局部测试margin证明其inactive；
- beta>0且2beta K0=1不被该严格margin路线覆盖。

路线B：

- 不剪裁；
- p_*是所有网格、状态、动作的正噪声概率统一下界，零概率分支明确删除；
- 检查beta^2 Delta(1-p_*)<=p_*；
- beta=0或单一确定原子另列，无此步长限制；
- floor只在已访问点成立、learned softmax点处严格正，均不等于上述全域证书。

同一固定p中有两个以上正原子时，路线B的不等式也是原风险全实域单调的必要条件。失败时可以拒绝该资格，或依法采用路线A；不得无版本地切换到另一风险目标。

## 4. 参考反向算序

以下为数学伪代码；本文件未调用或执行求根。

    U[N] := sampled_terminal_g
    for n := N-1 down to 0:
        for every grid node x:
            for every declared action a:
                for every noise branch l:
                    Y[l] := positive_interpolation(U[n+1], x + eta[l])
                    if route A: Y[l] := P_K(Y[l])
                mu := sum(p[l] * Y[l])
                var := sum(p[l] * (Y[l] - mu)^2)
                b := mu - Delta*beta*(sqrt(1 + var/Delta) - 1) + Delta*r
                z[a], residual[a] := solve_declared_h_with_reliable_residual(b)
            U[n,x] := max(G(n,x), declared_action_sup(z))
        seal full per-node error budget and all failure records
    return all required values, identity receipts, and error-budget evidence

该伪代码保留外层h的曲率与费用位置；STOP不再经过h。实际实现必须说明每个数值运算的误差和失败保存行为，不能将伪代码视为机器求解器。

## 5. 每层数值证据

目标是可靠地给出epsilon_n，使全网格
||U_tilde[n]-B_n U_tilde[n+1]||_infty<=epsilon_n。
终端另给e_T；全时域误差至多e_T+sum epsilon_n。

可按主文(C27)–(C30)组合方程残差、均值/方差、实际插值、动作次优、STOP、输出算术误差。负方差、非归一概率、未处理非有限数、未覆盖的求根或动作失败不得记为0。

对序列收敛必须证明e_T趋零及sum epsilon_n趋零。均匀每步o(Delta)足够；固定绝对容差或仅O(Delta)不足以保证原极限。

全部误差界必须对应同一模型、网格、law、实际数组及同一共同事件。保存两套不对齐的日志不能拼成联合证书。

## 6. 输出状态与范围

本批没有实例化网格、执行求根、生成样本、调用native/model/provider或训练。上述各数值证书尚无实际数值；实现状态为未执行，不能预填PASS。

若以后进行有限验证，它只能验证那个固定实例和菜单；定性极限本身也不提供有限bias、真实critic梯度、encoder全路径导数、reset/first-passage边界或语义质量保证。现有HIA可作为类型与算序载体，仍须保留这些独立合同。
