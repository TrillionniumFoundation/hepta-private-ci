# PRICE 全层加权界：严格区间资格结果

**已完成唯一一次冻结作业：79 项边界控制通过，原 31 对类别不等式全部严格为正。** 本阶段补足 `weighted_full_layer_v2` 对同一 merged 实数扰动族的数值向外包围；没有生成或训练模型，也不是新的模型质量对照臂。

原输出为 [RESULT.public.json](RESULT.public.json)，SHA `2b1e1fa11b678c6045dff5a7d5ac3e416e82e1e98a91b9c20db20896bfe8624b`，70,912 字节。原逐对进度 [PROGRESS.public.ndjson](PROGRESS.public.ndjson) 共 31 条，SHA `abd1a408c3c4ae7c3046cb6c0553f85f91ebd082dfcf5d1b6edb041979e40ea2`，57,188 字节；逐条与 RESULT 的记录相同。以下小数为从原整数端点向下截取的 18 位保守显示，原文件保留完整分子及分母。

| 项目 | 实际结果 |
|---|---:|
| 原固定错误类别对 | 31 |
| 严格排除 / 不确定 | 31 / 0 |
| 最小余量下端 | ≥ 0.075233257550892956 |
| 最小 margin / change-upper 下端 | ≥ 1.863912185215015339 |
| 固定边界控制 | 79 / 79 |
| 原 child 层与全局实数预算门 | W1、head、ACT、global 全部通过 |
| 执行后输入摘要复核 | 全部未变 |
| 墙钟 / CPU | 8.763472758 / 8.718686863 秒 |
| cgroup 峰值 / 上限 | 107,069,440 / 536,870,912 字节 |
| OOM / 超时 / 自动重试 | 0 / 否 / 否 |

## 1. 严格成立的范围

保持原 32 条已曝光历史 TRAIN 的 `h1[32,7,768]`，原捕获 F32 merged parent W1 和完整 head 作为精确实数，以及固定 bias、child ACT、原层/全局预算。允许任意全 768 行 W1 扰动和任意完整 head 扰动，是原 rank/support 族的外包络。每条用原 child 捕获 logits 的固定错误 argmax j 对原标签 y；未根据本次结果更换类别。

对该族内任意权重，每一条的固定错误类别 j 都严格高于 y。因此，**该实数族在这 32 条数据上至多 1/32 正确**。原本正确的一条仍可能变错；不能写成所有候选都恰为 1/32，也不由本界生成任何达到上限的候选。

原 v2 的 F64 计算也报告 31/31 排除；本次的新增证据是严格整数端点计算及其输入、资源和执行绑定。解析 Lipschitz 常量采用严格有理数 113/100、4/5，有完整全局导数依据；不声称原 binary64 上界逐位复现。预算仍保留旧 `.005/.0025` 经 binary64 解析后的精确有理数，没有扩预算。

本结果**不覆盖**任意原生 FP32 LoRA 因子路径、GEMM 次序、native GELU 误差或 native 范数门边界。原 3 条完整 CPU 回放产生的新 h1 也不属于这些缓存，不能继承本界。原标签为曝光 PRICE 标签，不是本轮新 ACT 真值；这里没有交易许可、泛化或 NDU 收益结论。若要在此定义下修正更多历史标签，必须离开某项固定前提或可行族，但本研究不建议放宽预算，也没有证明其他改动必然有效。

## 2. 算法及实际计数

完整数学、取整方向与误差包围见执行前冻结的 [DESIGN_ZH.md](DESIGN_ZH.md)。所有 F16/F32 输入先解码为分母 2^149 的精确整数；仿射内积在分母 2^298 下求和；非线性区间固定 Q128。|x|<8 使用 N=128 的积分 Taylor 多项式和有符号余项；|x|≥8 使用 Mills 尾界。π 来自固定 Machin 有理区间，开方只用 `isqrt` 和两侧平方检验，不用近似 erf/mpmath 充当区间真值。

实际完成 47,616 个 768 项精确点积，即 36,569,088 次仿射乘法；完成 47,616 个标量 GELU 包围，其中多项式 42,934、尾部 4,682、精确零 0，实际正项递推 5,538,486 次。另有 79 个预声明边界控制、范数平方和及文件身份检查。这些是解析权重运算，不能把“没有模型模块 forward”理解成没有计算。

固定 ACT 计费只复用已导出的 500,717 字节 packet 内的小张量；按原 v2 的定义，精确模拟 128 次 rank-one F32 乘法和 128 次独立 base 加法，再对固定 merged F32 差做实数范数平方和。本次没有打开、重新哈希、复制或下载完整 base。

计数保持为：0 encoder/PRICE/ACT 模块调用，0 GPU，0 训练、梯度或优化步骤，0 候选，0 新观察。**31 对数学判定和 79 个边界控制均不计入此前 116 个模型实验臂。**

## 3. 冻结、审查与唯一执行

最终协议 [PROTOCOL.declared.public.json](PROTOCOL.declared.public.json) SHA 为 `74102a343cc5ecfe5ccbfbf451914eac398c9dea53588a1316a2a78205dd1ab3`，同时固定五个源码及完整数学设计摘要。五个 Python 文件均少于 500 行；`bounded_io.py` 为先前已审 helper 的原字节副本。

首次只读审查发现 candidate manifest 实际为 219,353 字节，草稿上限 131,072 字节不足。修订只将该上限改为 262,144；**没有通过失败运行来发现或调试该门**。原协议 `373d7c60…`、五源及设计完整保留在 [unexecuted_v1](unexecuted_v1/)，其科学和控制执行次数均为 0。更正记录见 [PRE_EXECUTION_AMENDMENT.public.json](PRE_EXECUTION_AMENDMENT.public.json)，其余输入大小/形状的只读检查见 [PREFLIGHT.public.json](PREFLIGHT.public.json)。

执行前审查分别见 [SOURCE_REVIEW_ZH.md](SOURCE_REVIEW_ZH.md) 和 [ROOT_SOURCE_REVIEW_ZH.md](ROOT_SOURCE_REVIEW_ZH.md)。实际作业在 pocket4 的原有小 CPU 合同内执行，Python 3.14.4 标准库，`-I -S`、512 MiB、单 CPU、nice 15、180 秒；没有安装依赖、启动重型模型 worker 或修改服务策略。

唯一 job 为 `1a2c587df51-49c7-1dbca`，idempotency key 为 `c072-weighted-price-interval-20261229-v2-74102a34`。原工具终态为 `succeeded / exit_code=0 / output_complete=true / output_durable=true / terminal_publication_confirmed=true`；没有取消、超时或自动重试。公开生命周期摘要见 [EXECUTION.public.json](EXECUTION.public.json)，传输身份见 [SOURCE_TRANSFER.public.json](SOURCE_TRANSFER.public.json)。未删改既有私有缓存或 ACT packet；本阶段没有新建完整模型副本，因而没有需要删除的 base/tokenizer 临时副本。

原 RESULT 与 progress 保持字节不变；[SUMMARY.public.json](SUMMARY.public.json) 仅从这些原输出重聚合。独立结果审查读取原整数、协议/源身份、进度及生命周期，不重跑科学、控制或模型。

结果审查已完成：[RESULT_REVIEW_ZH.md](RESULT_REVIEW_ZH.md) 与 [INDEPENDENT_INTEGER_READBACK.public.json](INDEPENDENT_INTEGER_READBACK.public.json) 逐整数核对 31 条三项积、和、余量、比值，以及 83 项输入身份、原预算和生命周期。根审另见 [ROOT_RESULT_AUDIT.public.json](ROOT_RESULT_AUDIT.public.json)。最小余量对应原行 14，最小比值对应原行 0；两者不是新增选择规则。

## 4. 文件与私有边界

Git 包只包含源码、协议、数学说明、公开摘要、原标量/区间结果、执行与审查记录、以及未执行 v1 的历史快照。不包含原权重、h1/hidden 向量、完整模型、tokenizer 或私有 packet。

原工具回执另外保存在工作区 `private_weighted_price_interval/`，与 Git 研究目录分离。公开脚本中的工具假设和原摘要提供可复核输入契约；这些记录不声称证明行情或训练标签的外部真实性。
