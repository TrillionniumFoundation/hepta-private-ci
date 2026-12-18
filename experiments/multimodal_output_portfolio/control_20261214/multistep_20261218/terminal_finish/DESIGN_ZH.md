# 显式终止动作与真实生成预算

## 目标

本切片为冻结的MUNI图像特征decoder和fixed-grid prefix V2增加有成本的终止动作。来源与逐件字节身份见PROTOCOL.json。本文件冻结时尚未执行新增终止动作；质量目标不会进入动作选择。

## 原接口的工作量障碍

原cursor只允许沿25步主网格前进，且只有k=25是注册终点；每步恰调用conditional/unconditional两次decoder。对任何必须交付此原终点的成功策略，沿分段路径累加2(j-k)得到总NFE=50。暂停、保存或调度不会降低该数，也不会返还已花费工作。实际wall time还有额外调度与I/O成本。

因此，输出/成本选择需要其他合法终点估计器、其他decoder或可放弃终值。本次增加第一种选择，并保留原25步终点。

## 有成本的FINISH

在已核验的(z_k,u_k,context,model)上，k<25使用冻结FlowSampler.step做一次Euler步至模型时钟1：

\[
 \widehat z_1=z_k+(\tau(1)-\tau(u_k))v_\theta(z_k,u_k,context).
\]

tau使用上游alpha、sigma定义；实现直接调用原sampler，没有另写时钟转换。当前noise_scale=1、CFG=4、pred_type=v、rescale=0，应实际进入并完成两次decoder。k=25为原endpoint的恒等返回，新调用为0。

这是终点特征估计器。其MSE、cosine和检索质量须由实际输出评价；到达模型时钟1不保证高质量。它不直接产生图片像素，也没有把u_k处的latent当终点计分。

模型时钟u、实际wall time和NFE是不同量。一次大Euler步不会消耗1-u_k秒。动作wall/CPU包括finish校验与输出复制，不含cursor构造/恢复及质量计算；完整进程wall/CPU/RSS另行记录，包含这些工作。

## 预算、所有权与失败

8样本批次的完整单路径成本，在k<25为2k+2，在k=25为50。注册k=0/1/7/25，对应2/4/16/50批次NFE。预算不足在调用前拒绝；一旦开始尝试，TerminalAction实例被消耗，异常也不允许在同一实例重试。实际entered/completed/MAC始终记录；输出复制成功后才能置complete=true。

调用方须独占原cursor和实际计数器。这里没有为任意Python别名建立线性所有权或生产事务：重新包装同一cursor仍可创建另一候选。生产接线需要持久化消费身份和统一总预算owner，不能把私有字段当锁。

实验从已保存前缀恢复；继承的600次调用不会重跑或记成新工作。36次非恒等FINISH应新花费72批次NFE，12个恒等动作应花费0。672只表示这两项采集工作相加，未包含更早Natural36的其他采集/encoder/CLIP工作。各候选单路径成本不是整个候选集合的总成本。

## 连接全局NDU

真实状态须包含context、生成状态、模型时钟、剩余预算、真实耗时和前序receipt。可以比较：

\[
 V(s)=\max\{Q_{\rm finish}(s),\max_a\operatorname{CE}_{\rho(s)}
 [-C_a+e^{-\delta(s)\Delta T_a}V(S'_a)]\}.
\]

FINISH也有真实时间、费用和输出误差。质量target仅用于事后评价或训练数据标注，不能变成线上已知信息。输出、耗时和后状态须保留逐条联合配对；分别平均会破坏非线性NDU所需信息。

本次固定所有动作采集，不训练自然任务critic/actor，也不按target选最好动作。后续策略比较须固定utility、任务划分和真实成本，不能从同一八图批次的事后最好动作推出总体收益。四类encoder/decoder与像素/声音/视频交付还需要各自的实际完成操作。

## 冻结验证

全部48个case和所有质量结果保留。k=0须与原完整1步输出逐字节相同；k=25须与原25步输出相同。k=1/7为新近似，不预设质量必须改善。72个调用的六个输入轨迹字段须与原prefix相同状态处一致；这检查前缀及条件未被改变。

运行前验证源Git对象、旧源码SHA256、原11文件和全部47件V2来源；模型75个tensor实际读取后hash并在执行后重核，CPU RNG不变。资源、预算拒绝、重复终止、前缀保持和实际费用都在PROTOCOL.json中预先固定。独立质量重算和自然任务策略收益须分别留存实际证据。
