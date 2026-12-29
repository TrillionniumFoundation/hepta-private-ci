# 多噪声制造解数值研究：独立源码审阅

## 结论与范围

原稿为10901 B，SHA256 `932c29165deb9ed30922311edb5834661bd947a272ae40e4b2d1c1eff308e0c3`。本次只读其源码及范围文件，原件不改；在独立candidate中作热循环和返回保全修订，两个文件仅作AST/compile检查。没有import候选、NumPy数值执行、normal START、模型/native/encoder/目标调用。

在固定二维周期、两个已知动作和两种分别定义的风险问题范围内，未发现确定的数学符号或接口阻断。下述二分、CFL和收敛说明属于实数运算下的条件分析，不能把保存的F64宽度或残差自动升级为严格区间证书。

## 1. 周期平移与双噪声方向

`meshgrid(indexing='ij')`的第0轴是x，第1轴是y。`roll(values,(-ix,-iy),(0,1))[i,j]`取旧数组的`[i+ix,j+iy]`，按周期模索引。因此负roll号对应目标位置`x+shift[0],y+shift[1]`；四项权重给floor网格点与正邻点的双线性插值。实数权重非负且和为1，常数保持与保序方向正确；普通浮点权重和不自动成为精确有理1。

children按每一噪声列的+、-顺序保存，位移为`b*h ± sigma[:,j]*sqrt(m*h)`，概率均为`1/(2m)`。去掉漂移后的物理状态协方差是`h*sigma*sigma^T`；只有标准化噪声坐标的协方差是`h*I`，不能混成物理状态恰好单位协方差。

两个sigma矩阵的名义行列式分别为0.40、0.43，满秩有大余量。源码`z_j=(child[j,+]-child[j,-])/(2*sqrt(m*h))`一致趋于`(sigma^T Du)_j`，符号、转置和sqrt(h)尺度正确。这里只核固定m=2，不声明任意维实现已验证。

## 2. 外生ell与已知HJB值

参考函数为`u=C+a(t)*(cos(x)+sin(y)/2)`，`a(t)=0.2*exp(-0.3*(1-t))`。源码u_t、两个一阶和两个纯二阶偏导相符；交叉偏导为0，所以生成元没有漏掉本例非零交叉项。

每个动作外生函数固定为

\[
\ell_a=-u_t-\mathcal L^a u+\beta u+\kappa u^3+\nu R(\sigma_a^T Du)-d_a.
\]

代回给`u_t+L_a u+ell_a-beta*u-kappa*u^3-nu*R(sigma^T Du)=-d_a`。`d=(0,0.04)`，故两动作max为0，动作0达到等号。周期光滑、有界导数、常数满秩系数及原声明控制/递归方程假设下，经典验证可将u识别为这个制造问题的值函数。最优动作刻意已知，不是未知策略学习的实验。

running只调用固定exact和参数，不使用当前solver的Y、Z或values；ell外生条件在实际接线中满足。component/radial在running和step中传入同一个kind。两者各自使用制造的ell，所以误差差异不是同一固定PDE下的模型质量比较。径向风险有旋转不变性，分量风险一般没有，不能称二者完全等价。

## 3. CFL与超步长反例

令`f(r)=tanh(r)^2`，则`|f'(r)|<=4/(3*sqrt(3))`。component每个偏导均满足此界；radial梯度为`f'(norm(z))*z/norm(z)`，0处连续极限为0，每个坐标同样受此界约束。RHS对子值的实数偏导为

\[
\frac1{2m}\mp\frac{\nu\sqrt h}{2\sqrt m}\partial_jR(z).
\]

因此`nu^2*m*h<=27/16`是该固定格式充分的保序条件。global/local最大h=1/8，名义左侧最大0.1225，远小于27/16。正插值和严格递增的隐式逆根保持此方向。

outside专门另用nu=1、h=1，左侧2超过27/16。四子值产生`z=(atanh(1/sqrt(3)),0)`；此时增加第一个子值的RHS导数为`1/4-2/(3*sqrt(6))<0`。两风险在这一轴向例相同；1e-5仍在负导数邻域。48步数值负变化须实际测量，不把手推当返回。

## 4. 48次根界与残差

`F_h(y)=(1+beta*h)y+kappa*h*y^3`在固定非负beta/kappa/h且`1+beta*h>0`时严格递增。RHS为q时实数根位于`[-B,B]`，`B=abs(q)/(1+beta*h)`。48次理想二分后宽度不超过`2*B/2^48`，中点误差不超过`B/2^48`。若有真正实数残差上界epsilon，根误差还满足`epsilon/(1+beta*h)`；普通F64 residual不是自动有向外包。

本例宽松的实数幅度检查：`|u|<=0.4`、`|ut|<=0.09`、梯度界0.2/0.1、生成元绝对值<=0.1035，component风险<=2、radial<=1，故`|ell|<1.72`。单位时间推进粗界`|V|<=0.4+1.72+1.4=3.52`。原48步与1e-12阈值在量级上合理，但没有证明全部IEEE计算图；浮点比较可能改变二分分支，width=0不等于数学误差为0。

candidate仅把hot-loop `mid ** 3`改为`(mid * mid * mid)`，保留外侧系数括号，没有改成不同结合顺序的`kappa*h*mid*mid*mid`。残差仍用原`root ** 3`表达式。实数方程不变，浮点逐词结果不承诺相同；这是新候选版本，不回填原稿结果。

## 5. 收敛检查的识别范围

无插值local使用固定64×64点与精确函数采样，光滑性给单步O(h^2)一致性；最后比例[3,5]是预声明有限检查，不是定理。global同时取dx=2*pi/(4n)=O(h)，双线性误差每步O(dx^2)，稳定累积通常给O(h+dx^2/h)=O(h)。最细误差小于最粗四分之一须实际确认，不能保证必过，也不能从联合细化数据单独识别时间误差阶。

## 6. 明确保全修订

每种kind的local完整返回先保存`LOCAL_<kind>.original.json`，outside完整返回先保存`OUTSIDE_<kind>.original.json`，随后进入重global循环。8份原global ROW加4份local/outside，共12份返回各自fsync并完整读回。阈值失败不丢弃完整返回。

失败报告同时记录local/outside/global已完成返回、各文件bytes/SHA、当前stage、正在保存的完整pending_original。global已返回row也在保存前进入失败前缀。若写FAILURE本身失败，首异常保持并附加保全异常。SIGKILL/硬资源终止不能保证Python异常处理器执行；此前已成功封存原件留在目录，必须结合实际normal终态和外层归档判定，不能以文件存在称成功。

这次没有把所有内部root数组逐步额外保存：保存范围仍是原global最终NPZ、原global行和新增的四个已返回local/outside摘要。函数未返回的内部迭代不伪造完整返回。过程被杀时可能只有已封存前缀，未知范围仍未知。

## 7. 成本与固定上限

global标量二分更新为`2 kinds * 2 actions * 48 * sum(n*(4*n)^2)=920125440`；local为`2*5*2*48*64^2=3932160`；outside为`2*2*48=192`。合计**924057792**，来自504次向量/标量inverse调用。显式乘法去掉hot-loop通用三次幂，但没有减少9.24亿个标量更新、np.where分配或48步矩阵。没有基准测试，不能保证更快多少或及时完成。

原CPU软/硬220/230秒、单文件64MiB不变；240秒墙钟、2GiB内存、1CPU和nice15仍须由正常runtime配置执行。没有把上限改成成功保证，也未改变分辨率、两种风险、六个数值验收条件或自动重试。新4个小JSON及完整读回计入同一预算。

## 可复核原件

- `original/numerical_study.py`：原稿逐字副本，原目录仍未修改。
- `candidate/numerical_study.py`：新独立v2候选。
- `CANDIDATE.patch`：完整统一差异。
- `STATIC_RESULT.json`：原/新SHA、2 AST、10个完全不变函数的AST比对、0import/0数值。
- `REVIEW.json`：本次限定结论、计数与真实剩余验收条件。
- `HANDOFF.json`：完整文件清单、源码包和下一步授权边界。
