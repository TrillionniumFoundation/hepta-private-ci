# 固定历史图与原 finite NDU 的静态核对

完整读取原 finite_ndu.py (ffd10b2e…)、joint_history_graph.py (97c4af77…)及区间/整域两核。仅字节/AST，不import、构造图、求根或更新；这不是实际资格结果。

七坐标、text/image资源费1/2、持时binary64 .3/.5、budget3、两符号结果均与原程序一致。静态手计25 history、12动作核、95 STOP portfolios。
seed及四质量分支、spent、单输出与text/image组合STOP均保留字面量公式。p仍为C(.15)+(C(1)-2*C(.15))*sigmoid(logit)，没有预折叠成C(.7)。
logit的encoder/gap/feedback/depth链完整；driver的alpha/beta/c沿用原七参映射。共享参数在全部节点复用，不能把alias看成独立输入。

physical_best在整个x=tanh(theta0)∈[-1,1]稳定：positive减seed至少329/1000，seed减negative至少9/1000；positive同斜率，最早spent严格优。预算3最多一个image。检查旧/新Float实际max与此结构逐history一致，未假定libm零误差。
此论证不冻结最优action/delivery，它们可切换。完整policy映射含所有25history，固定fold仅遍历其可达部分；控制动作不使用隐藏标签。

Point固定policy返回值及七梯度；optimal_value只取值区间，不对max求导。h固定，noise归一化sqrt(p(1-p)/h)及p间接导数保留。
公共域给m=8419/10000及正continuation偏导；最优值传播依赖单调性，不能仅用根唯一性替代。
STOP粗盒加最多3事件给child域闭合；任意大盒输入一次事件不必闭合，新增反例不clipping且下一超域child被拒绝。
Domain的七维欧氏范数界包含全部有序混合项。主mask只限制实际提交，不删除后三维梯度/曲率记录。

原Float ghat误差由严格固定policy梯度端点epsilon承担，原Float选路差由delta0/delta1承担。Taylor只用于同一pi0在实际stored F64步长整段。
主LB-delta0-delta1针对新实际pi1与旧最优；LB-delta1仅针对新旧实际policy。独立区间增益矛盾须失败，非正/NULL保留。
静态未见原公式对应错误；结论不包括实际资格通过、普遍正收益、全局神经策略、连续方程或真实模态性能。

