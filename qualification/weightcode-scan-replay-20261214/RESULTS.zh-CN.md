# WeightCode SCAN：真实复现、固定消融与结论边界

## 已完成的结果

已在隔离的本地 CPU 环境真实执行固定的已发表权重编辑程序，重建出与原论文记录**完整参数哈希一致**的模型，并独立复核全部保存后的参数及逐样本预测。原 Kaggle CPU 请求首先执行并收集，明确在下载公开输入阶段遇到 DNS 解析失败；因此成功科学结果属于**本地回退**。云端失败回执和完整日志与成功结果同时保留。

模型有 803,975 个 FP32 标量参数。实际参考前向主要执行 **FP64 运算，最后把 logits 转为 FP32**。主程序改变 257 个参数，约占 0.03197%。它重放了已发表的程序，没有调用 LLM、重新发现编辑程序或执行上游 agent skill。

| 固定候选 | 改动标量 | 新命令正确数 | 新命令准确率 | 旧命令正确数 |
|---|---:|---:|---:|---:|
| 原始模型 | 0 | 0 / 2,568 | 0% | 996 / 1,000 |
| 仅 embedding | 128 | 0 / 2,568 | 0% | 996 / 1,000 |
| 仅 output row 与 bias | 129 | 683 / 2,568 | 26.5966% | 996 / 1,000 |
| 完整已发表编辑 | 257 | 2,563 / 2,568 | 99.8053% | 996 / 1,000 |

两项消融在执行前写入冻结协议，计算顺序、参数支持和时间门均已固定；没有根据测试结果调整程序或选择另一候选。完整编辑在旧题上逐行 `fixed=0, broken=0`。这说明旧题的正确/错误集合保持一致；它不是对所有可能输入或所有未计分位置的行为不变证明。

仅替换输出层已经带来部分能力，单独替换 embedding 没有让整条新命令变为正确。完整组合又比仅输出层增加 1,880 条正确命令。这是这套固定构造的机制证据，支持 embedding 与输出解码相配合的重要性，不能推广成其他模型或任务的普遍定理。

## 参数与数据身份

本次实际保存、重新载入并独立计算的 canonical 参数哈希为：

| 对象 | SHA256 |
|---|---|
| 原模型 | `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc` |
| 完整编辑模型 | `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0` |
| 仅 embedding 模型 | `9ebb60fa5b49822018bf173fec8fecfe1db2d9c83e62fc3ef27862230fae371d` |
| 仅输出层模型 | `55dd4bf7854be5438f932a1b58db9e67f40e94a60a9bd5af9c9189cd4dd70b04` |
| 重建测试数组 | `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a` |

独立收集端核验通过 31 项 artifact 哈希，并检查了保存后的完整 child、两套消融权重、全部逐行预测、正确性 mask、测试数组身份和每组改动支持。NPZ 容器哈希与 canonical 参数哈希分别记录，避免把文件封装差异当作参数差异。独立核验没有再调用模型或编辑程序。

科学执行使用锁定的 NumPy 2.5.4、Python 3.12.16。独立读回器使用当地已有 NumPy 2.3.5，仅解析已保存数组、计算字节哈希和整数计数，没有重新执行数值前向。完整运行参数与 BLAS 信息在证据包内 `science/environment.json`。

## 时间和真正的计算成本

| 阶段 | 实测秒数 |
|---|---:|
| 整体回退执行，包括输入复核与隔离环境准备 | 200.126 |
| 主科学流程，包括重建、经验复核、编辑和主评估 | 150.199 |
| 已发表程序重放，包括全部无标签模型查询 | 96.809 |
| 原模型与完整 child 的配对评估 | 50.434 |
| embedding-only 评估 | 24.090 |
| output-only 评估 | 20.928 |
| 主流程加两个消融 | 195.219 |

这些时间互有包含关系，不能逐行相加。整体预算为 600 秒，已发表程序自身保持官方 300 秒期限；程序完成后继续执行了两项消融，没有为消耗预算而空转。

被审阅的固定源码指定：编辑程序本身查询 15,195 条模型输入；经验复核另查 65 条；主配对评估为 7,136 条；两个消融合计再评估 7,136 条。全部完成时共 29,532 条前向输入，按序列长度 59 计为 1,742,388 个输入位置，含 padding 和输出槽。详细来源推导见 [源码审阅](SOURCE_REVIEW.md)。这说明“只改 257 个值”不能单独用来代表总计算量。原作者发现该程序时使用 LLM 的成本没有在这次重放中重新发生，也没有被计入这次 CPU 时间。

## 测试输入的暴露范围

程序拿到完整已知权重、模型结构和 1 条 primitive / 64 条旧命令的带标签经验。它生成完整 SCAN 语法，查询全部 13,203 条不含 jump 的命令，并查询 964 条抽样 jump 命令及其替代参考。因此最终测试标签虽然没有传给固定更新程序，测试输入形式并非全部未知。

保存结果显示，新测试集 2,568 条中有 299 条输入曾被更新程序实际查询；旧测试集 1,000 条输入全部落在其实际查询集合。完整语法枚举包含全部测试输入。

以下分层为执行结束后对已保存数组进行的**描述性分析**，没有新增 forward、调整程序或候选选择：

| 新测试命令分层 | 数量 | 完整编辑正确数 | 仅输出层正确数 |
|---|---:|---:|---:|
| 更新程序实际查询过该输入 | 299 | 298 | 88 |
| 更新程序未对该输入调用模型 | 2,269 | 2,265 | 595 |

这支持该构造在已知语法内向未查询命令的扩展能力。它不支持“模型从来没有接触过这些输入的规则形式”的更强说法，也不意味着对开放域未知分布已证明有效。

完整编辑仍有五条新命令失败：`jump and jump`、`jump and look`、`jump and walk`、`look and jump`、`run and jump`。没有把它们删掉，也没有在看过这些结果后再修模型。全部预测与目标见 `posthoc_descriptive_strata.json`，可由 `describe_saved_predictions.py` 从保存结果重算。

## 云端尝试与本地回退的来源

原云请求为 `weightcode-scan-replay-20261214-91d79-v1`，provider key 为 `hc-136d0da68b74f0f65d0d7fe40d75a7ace31bd939`，kernel 为 `152040728`、version 1。原请求获得明确 `ACCEPTED/ACKNOWLEDGED`，随后终态为 `ERROR`，最终官方收集状态为 `COLLECTED`、`compute_succeeded=false`、`remote_effect_unknown=false`。

完整保留日志将失败定位到 `public_input_downloads` 阶段：Python 3.13 报 `URLError`，底层为 `socket.gaierror: [Errno -3] Temporary failure in name resolution`。该阶段在模型程序执行之前。计划声明允许网络，不能据此声称运行时下载网络已经可用。日志没有给出具体失败 hostname，报告也不补造。四个预期科学产物没有从该次云任务取回；失败日志本身已完整取回并核对 SHA。

本地回退保持相同冻结 worker `2dc6b464b095edbcd5acd7ae9da766ebe0ba59545bdb8cbc23c0ddf4ace6ecf4` 和 payload `0ae999c35e9629501b8d6648e2f245824e877eb232afc1a04607374138e2f24f`，使用已下载的公共输入作为缓存，并重新核验全部字节。没有重投原云请求，没有修改原云回执，也没有把该实验替代 PFT R2 / R3 的未解决历史状态。前者的 Kaggle 预留 retirement 和后者的 dispatch/authentication 问题另有各自证据。

## 对 parameter field / FBSDE 研究的含义

本次复现给出了一个可信的正例：利用已知模型、语义结构先验和前向查询，可以构造一个只改变小部分权重、在固定任务上显著增加能力的参数变换。该程序更接近 `delta_theta = G(theta, layout, experience, forward_theta, grammar)`，不是只凭一个 initial input 和最终 solution 求出原始整张参数场。

它没有给出历史权重的唯一性识别，没有证明 input/output 两端边界可以直接反求任意 LLM 全参数，也没有运行 FBSDE 或测量 Hepta 多机训练。将 centroid 求和和 margin minimum 分配给多个节点在算法上有可分解部分，但此处的单机 replay 没有提供通信开销、容错条件、跨节点数值约束或相对梯度训练的系统效率数据。

因此，这次关闭的是“这个已发表权重编辑程序能否按固定来源真实重放，以及两项局部机制消融的结果是什么”这一具体问题。它没有关闭用户原目标中的全参数可识别性、开放域泛化、原生 FP32 规模验证和高效去中心化训练问题。

## 完整证据

核心文件位于 [evidence/local-v1](evidence/local-v1)：`reproduction_result.json`、`collection_verification.json`、`artifact_manifest.json`、`submitted_source.json`、`execution.json`、`posthoc_descriptive_strata.json` 以及完整 `science_artifacts.zip`。ZIP 大小 9,184,618 B，SHA256 为 `9635e5977cf97196c5f509c500f67afc90102d1c45f96bcb56e4716238356574`，含三套完整 child 权重、配对与消融预测、程序生成的 delta、实际日志、环境信息和许可证。云失败资料在 [evidence/cloud-v1](evidence/cloud-v1)。

来源固定为 [官方 WeightCode commit](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)、[HF revision](https://huggingface.co/datasets/Boom5426/WeightCode/tree/4c27541829737b8a4c438634d12792043409706d) 和 [SCAN commit](https://github.com/brendenlake/SCAN/tree/c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f)。源码和数据许可证随包保留。冻结条件见 [PROTOCOL.md](PROTOCOL.md)，完整输入字节身份见 [SOURCE_BINDINGS.json](SOURCE_BINDINGS.json)。
