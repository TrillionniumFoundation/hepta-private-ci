# 冻结候选池的部署算术校准：结果与存储证据复算

## 主要发现

**原始 head 的 FP64→FP32 部署偏差是第一轮性能损失的重要来源；修正这一项以后，已冻结 hidden 候选仍有额外改善，但消息减频的严重退化仍未解决。**

本轮严格复用父实验六个 hidden baseline 与 288 个候选的参数和 θ，没有新增或优化 θ。只将训练特征生成与八列 design 构造改为部署同样的 FP32 算术，然后将完成的 design 转成 FP64 做原 ridge solve，并把 head cast 回 FP32。center/scale 完全沿用父实验。独立 fresh 使用新的 196xxx / 206xxx seeds，未复用首轮 fresh 样本。

| 六模板等权平均 MSE | 新 fresh ID，stride 1 | 新 fresh OOD，stride 1 | ID，stride 8 | OOD，stride 8 |
|---|---:|---:|---:|---:|
| original_frozen | 1.347696 | 1.444552 | 5130.390713 | 5128.795869 |
| matched_frozen | 0.087083 | 0.172946 | 531.042911 | 523.321975 |
| program16 缓存池 | 0.007051 | 0.015878 | 148.330385 | 144.040320 |
| random16 缓存池 | 0.009476 | 0.019307 | 74.577025 | 73.926497 |
| adjoint16 缓存池 | 0.007036 | 0.013246 | 232.561558 | 230.303560 |

完整 240 份分数与全部 cohort/stride 均在 JSON/CSV 中，不省略 stride 2/4 或不利模板。此表是固定条件下的实验结果，不能据此宣称任一优化器一般占优。

## 算术校准的同样本证据

第一轮比较同时改变了训练/validation 数据与物理计算精度。本轮额外保留原 head 在**同一批原128个训练输入**上的 FP64 与 FP32 预测，分离了样本更换这一混淆。

以 seed 65203 原 hidden baseline 为例：

| 同一训练样本上的计算 | MSE |
|---|---:|
| 原 head，原 FP64 features | 0.021329 |
| 原 head，FP32 features/design/head 部署 | 5.080899 |
| 校准 head，同 FP32 features/design/head 部署 | 0.111436 |

对应训练特征的最大绝对 FP64/FP32 差仅约 **1.633e-7**。该 baseline 固定 head 对未标准化特征的 `sum(abs(slope/scale))` 约 1.4146e8，因此微小特征误差可被大幅放大。新的同样本比较直接支持“部署算术偏差会造成重要损失”，不再仅是不同数据集误差大小的推断。

对固定 query 分支，保持 center/scale 后，有

\[
|\Delta\hat y|\leq\sum_i |w_i/s_i|\,|\Delta f_i|,
\]

另加 head cast 与有限精度点积的误差。本式是局部读出误差上界，不表示实际 backend 误差一定沿最坏方向。这里的部署差异还包括输入 cast 与 design 算术，不能把全部影响单独归因于某一个浮点运算。

在新 fresh 上，stride 1 的 matched_frozen 在 12/12 个 template/distribution 组合都优于 original_frozen；全部步幅 48 个组合中为 47/48。唯一例外是 65201 / ID / stride 8：MSE 从 22.658784 变为 23.067848，仍完整保留。

## 校准以后，hidden 候选还剩多少增益

以 matched_frozen 作同算术基线，stride 1 的 36 个 pool/template/distribution 比较中，34 个 combined MSE 严格下降。另两项是 65323 的 random16 在 ID/OOD 下与基线完全相同：该池在 development 选择时触发 baseline fallback，所选 index 为 -1。没有用 fresh 改选候选。

这支持一个范围明确的结论：在这个八 Cell、两条 cross edge、三维 message 和八参数 head 的既有系统里，父候选池中的 gain/bias 编辑能在修正 head 部署算术以后进一步改善低维通路的任务可读性。实验没有新增 Cell、学习图结构、改变消息表示或提高 head 参数数。

三个 pool 由不同原方法生成，其中 adjoint16 的 θ 轨迹优化的是父实验 FP64 训练目标，并不是本轮校准目标。这里只重新校准已封存候选并重做 development 选择。因此不能将该表称为在新目标上公平重跑的 optimizer contest，也不能将 `adjoint16` 标签解释为本轮执行了新的 BP。

本轮每个池又观察了16个校准后的 validation 候选。不能清除原实验16次开发观察的历史，也不能只计这轮没有 backward 就宣称端到端搜索完全不用 BP。新 fresh seeds 用于评估本轮预先固定的完整流程。

## 保留性和消息陈旧度仍有失败

以**同模板、分布与步幅**的 matched_frozen B MSE+0.005 为参照，144 个搜索池保留性结果如下。

| stride | 失败 / 36 项 |
|---|---:|
| 1 | 1 / 36 |
| 2 | 16 / 36 |
| 4 | 18 / 36 |
| 8 | 20 / 36 |
| 全部 | 55 / 144 |

stride 1 唯一失败为 65323 / OOD / adjoint16 缓存池：B MSE 0.036377，matched_frozen 为 0.024171，差 0.012206，超出 0.005。保留性是观测结果，不是能在 fresh 中触发重新选择的门槛。

包括 original_frozen 与 matched_frozen 的五个 arm 中，stride 2/4/8 相对同模型 stride 1 的 **180/180 个 combined MSE 都变差**。只校准 stride 1 算术并未获得抗陈旧消息能力；全部 head 在 stride 1 上拟合，在其它步幅上不重拟合是本协议要求的干预。

例如 ID 的 matched_frozen 平均 MSE 随 stride 1/2/4/8 为 0.087083、12.785961、105.051348、531.042911。逻辑消息负载同时是 960、480、240、120 bytes；这组数据证明当前接口和 head 对通信频率敏感，不能作为廉价 WAN Neural Circuit 已成立的证据。状态概率质量门槛通过也不能替代输出鲁棒性评价。

## 完整成本与身份

源码先冻结于 `70eb20423e8a5dacd222c0c867fb09b5478dcca4`，全候选 fit 先发布于 `a110273fcac49b3cf68551689c8ac6844043878e`，然后才运行独立 fresh。父 fit 是 `5b6aec2971b1a75e3132296e32867f23453e79c4`。

| 阶段 | 完整 wall，含 imports | CPU user+system | FP32 forward | episodes | head solve | backward |
|---|---:|---:|---:|---:|---:|---:|
| 增量 calibration fit | 39.640646 秒 | 39.490793 秒 | 588 | 56448 | 294 | 0 |
| 新 fresh | 116.007443 秒 | 115.813495 秒 | 240 | 245760 | 0 | 0 |

原搜索 fit 另耗65.127324秒 wall，仍属于这批 θ 的生成历史。表中没有包含研究、实现、审计、先前实验和外部开发成本。物理 FP64 forward 在本轮为0；FP64 head solve 仍真实存在，不能用“无 BP”掩盖这些计算。

fit archive 含331个文件，SHA256 `6976537ff0745719f09e1edc78821fd74d6ec60f2443364e7714e705958f08d1`。fresh archive 含258个文件，SHA256 `168d21b84b924444c2ba8085a6ead884a18780cfc90f40506d13ff5e66e0408e`。每个 archive 成员都已回读核对 size/SHA256；原始回执、日志、全部候选与不利结果均保留。

## 存储证据复算

`audit_calibration_fresh.py` 以独立数组算术路径复核 3,992 项检查，0 失败；全部240份保存预测与重算结果 bitwise 相同，同时满足 FP32 点积误差包络。它核对固定 candidate seal、327个fit seal文件、12份新fresh数据生成、选定artifact/hash、combined/A/B指标、逻辑负载与记录的状态门槛。复算过程中没有模型 forward、head solve、refit 或候选调整。

本轮执行器与这份存储复算脚本由同一协作者实现，所以这是独立计算路径的证据核对，不是独立作者的第三方认证。另一协作者已在执行前静态通读执行器、协议与被固定的 engine，未见阻断语义错误；完整 fit 的外部数值复核另行保留。fresh 全状态未存，此次只核对原记录的状态门槛，没有重演完整物理轨迹。

`CALIBRATION_FRESH_AUDIT.json` 保存每项检查、全部输入/输出文件身份、范围限制和执行回执；配套表包含全部分数、保留性、paired differences、消息陈旧度、cohort均值和只改head的校准效果。描述性 episode 区间不构成六模板之外的模型总体或用户数量 scaling law。
