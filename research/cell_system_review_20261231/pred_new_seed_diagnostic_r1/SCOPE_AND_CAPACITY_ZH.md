# 新种子 PRED 诊断 R1：冻结范围与容量证明

本切片只检验两个已知失败任务族上的固定方法，不是新任务族测试，也不授予采用、真实 Agentd 学习或 RSI 权限。科学执行尚未开始。最终是否完整完成，必须同时依据原外层退出码 0、子进程退出码 0、FAILURE 明确不存在、两份完整族归档及全部计数/数值门；CLOSED 文件本身不构成成功。

## 1. 比较对象与读取时点

固定 4 个非特权方法：原 Gaussian 33×33 节点滤波、原 direct-complement 计数滤波、原 rho=1/128 基线、原 rho=0 基线。另保留已知真实 p/h 的 oracle，仅用于诊断评分。四方法都只接当前观测与自己的旧状态；生成器的真隐态、家族、seed、真实参数不传入方法。

每族 16 个新 seed，每 seed 生成一条 64 步真实隐态/观测流，再整体取反形成镜像。合计 32 个独立 seed 单元、64 条依赖流、4,096 次传入观测；底层新生成观测为 2,048 个。镜像两个方向不能当两个独立样本。旧九组已读历史/预留范围与本次 32 个数据 seed、两个统计 seed 已通过独立字节/AST 审计；这个结论不证明 PRNG 的数学独立性，也不覆盖未读的任意仓库。

初始符号为均匀先验，首个观测没有 hazard 转移。forecast 在当前观测到达前读取；隐态 posterior、参数均值及交叉协方差在观测之后读取。记录 65 个完整状态，包含 t=0。Gaussian/direct 保留参数与符号联合分布，theta 在一条流内固定。rho 的语义仍是原实现的“重抽假设、保留符号边缘、再作隐态转移”，不能把它等同于真实隐态 hazard。

两原 NPZ 保持各 181 个 F32 字的精确原文件。两文件只在原 index 180 reset 字不同；没有重新训练、调 bank、拟合 readout 或改阈值。原 bank 的真参数支持缺口与 continuous prior 的模型类差异同时存在，所以结果不能仅归因于 rho 一个参数。

## 2. 评分与统计

主比较预先固定为各族 Gaussian minus rho=1/128 的全时段 latent log-loss。保留所有五路评分及六组预定差值，完整报告正、负、混合方向与成本，不能事后选择最强基线。

原始两个正输出、log-joint 与严格 plus > minus 的动作全部保留。评分副本按两输出总和归一化，原始归一误差限 1e-12，不 clip，不改方法状态或动作。另存原 raw NLL、原基线 log-joint NLL、最大评分归一扰动，使这项数值约定可独立复核。每步 forecast proper score、latent proper score、分类 utility、known-law 条件风险都保留。条件风险是给定观测历史的名义已知律期望，不是额外生成的真实隐态标签。

每族先平均每对镜像，再对 16 对等权汇总。2,000 次固定 seed 的 pair bootstrap 仅给描述性、未校正区间；没有 p 值、可重复采用规则或 RSI 统计验收。所有比较共用族内相同 resample 索引矩阵，不重抽科学样本。

## 3. 一般流的完整容量界

旧 constant/alternating 支持定理不适用于本次新流；本合同采用所有槽都必须保存的上界，包括负零原 bits。仅正零位模式可由已资格的帧 codec 稀疏表示；不依赖任何实际压缩率。

每流 Gaussian 共 65×2×33×33 = 141,570 槽。direct 共

\[
2+\sum_{t=1}^{64}2t(t+1)=183,042
\]

槽。因此 64 流共 20,775,168 槽，完整 F64 位模式占 166,201,344 字节。每族 32 流：

| 项目 | 字节/数量 |
|---|---:|
| Gaussian 槽数 | 4,530,240 |
| direct 槽数 | 5,857,344 |
| 全部 raw F64 | 83,100,672 B |
| direct 位图最坏总和 | 732,704 B |
| 帧数 | 4,160 |
| 每帧 header + checksum + 最大 metadata | 2,072 B |
| 流 header + footer | 76 B |
| 全部 trace 上界 | **92,452,972 B** |

两族各有自己的 header/footer，总 trace 上界为 **184,905,944 B**。每族 trace cap 96 MiB，sidecar cap 16 MiB，归档 cap 120 MiB；使用 ZIP_STORED。两个原基线另保存每族 shape=(2,32,65,12,2) 的完整 little-endian F64 log-joint，不以只保存终端输出替代状态。

一条 complete RECORD 上限 256 KiB，INPUTS/PROTOCOL/MANIFEST 各最多 64 KiB，TRACE_INFO 最多 4 KiB；原 NPY 为 798,720 B 加有界头。所有侧件含 manifest 后再检查 16 MiB。每族 120 MiB 严格小于普通 research profile 的 128 MiB 单文件 artifact/fetch 界；两件加有限标量产物总 cap 256 MiB、工作目录 cap 512 MiB。该配置是一条预注册科学调用、两份事前声明的完整族输出，不拆样本、不漏 joint、不靠 gzip，不修改原 R0/R1/R2 的 26/30/31 MiB 历史门。

新流格式 HPTNSD01 与原 HPTGTR01 区分。仅复用不改字节的 encode_frame；新家族容器独立声明/核验 4,160 帧和 10,387,584 槽，完整 footer 必须实际读取。

## 4. 独立复核及成本

保存件复核不导入或调用原 actor：

- Gaussian 使用原节点 literal 的独立概率方程。
- direct 使用半区 Beta/binomial 积分比率与双前驱 gather；原 actor 使用 scatter。
- 原基线使用同一原 NPZ 的独立概率域 redraw/transition/emission。
- Oracle 另以整数两态路径质量重算，与主 Fraction 每一步精确相等。
- 全 8,320 帧、20,775,168 槽、原 log-joint、逐步评分与镜像身份都逐项检查。
- 生产端原状态 bits 的逻辑 digest 与独立 decode 比较，完整原 baseline log-state digest 与 NPY 比较，保留每个负零 bits。

预先固定 29 类 API 的 entered/completed/failed 门。Gaussian primitive contributions 精确 17,702,784；direct 上界 22,364,288。原基线每种各 4,096 个 forecast/step/output，独立复核另记 8,192 次 continuous transition 和 8,192 次 baseline transition。构造、读原字段、逐状态 summary、独立 oracle、解码、评分及统计分别计时。新样本只能在源/NPZ/rule/环境 guard 全部通过之后生成。

CPU 300/330 秒，主墙钟 360 秒，外层 390 秒，AS 1 GiB，自动重试 0。科学与保存件复核共用同一原数据；结束还要核 source、所有文件/目录 fsync、总字节与最终墙钟。硬终止时缺失的实际计数保持未知，不从 planned 数倒填。

## 5. 明确的结论边界

本次是合成已知 HMM 法则、有限 seed 的数值和收益诊断。两 continuous 方法的理想实数关系、实际 F64 一致性门与任务收益是不同问题。更好的 log-loss 不自动保证更好的离散动作 utility；真实 owner、physical clock、Cell 长期学习、群体收益或 RSI 采用权限都不由本面板提供。

SOURCE_FREEZE_R1.json 中 Git blob 字段首先是内容身份；是否能独立下载必须以实际已上传对象或固定提交为准。完整输入 ZIP 保留全部原字节。原 source-freeze 的 0 执行事实保留，后继真实执行使用独立记录，不覆盖旧 UNKNOWN。
