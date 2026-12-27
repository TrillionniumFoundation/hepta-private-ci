# Protected2271 原球 QP：前缀续接与保留的负结果

首次本地进程完成精确预检后，在错误的 libc.fegetround 源码绑定处失败，QP调用为0；原始失败完整保留。唯一续接恢复已验证前缀，改用libm取得该符号，累计两科学进程、首次1QP、1F32候选、0模型/梯度/DP。未重复2271 baseline点积、储存余量行或2914端点检查。

SLSQP返回status8及有限向量。唯一存储候选通过R4，但eta=.5与四个固定logit区间失败（2117、2203、2263、2277），未采用。精确非负乘子下界只排除本次固定reserve/MU的连续内域在R4中的可行性；KKT、全B49排除、实际FP/OOS/NDU资格均未获得。负primal-minus-dual来自原始向量不可行，不能作为可行点的duality gap或数值最优性声明。

续接worker CPU4.670672236s，累计含旧失败6.339727045s；首次QP CPU1.977017875s。完整当前/历史计数和监督器真实成本在原结果中，不能省掉第一次预检成本。

PROTOCOL_PUBLIC_PINS_ONLY.json故意省去全部私有前缀body（含B49几何）；它不是可执行协议。精确协议、完整输入、候选、H、raw multipliers和全部原始后验仅保存在私有Library档案。此目录不含权重字节、H数组、原始geometry或私有protocol diff。公共后验只复制既有标量字段，未增加科学计算。
