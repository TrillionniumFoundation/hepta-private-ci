# 两 token 边界候选：最终冻结与启动接合独立审阅

## 结论与观察范围

**在冻结候选的注册输入与 Linux CPU 执行路径内，未发现阻止首次受管运行的源码接合问题。** 这是静态审阅与文件身份复核，不是模型成功结论。执行者仍须分别核实 `protocol_completed`、`target_boundary_solved`、`protected_top1_preserved`、`parent_restored`；外层 `complete=true` 不自动表示目标解出或保护未变。

本次承接 `TWO_TOKEN_BOUNDARY_PRE_FREEZE_REVIEW.md`，补读最终 observer、完整 `run_boundary.py`、`launch_boundary.py`、部署 outer、打包与 argv 生成器、相关 mock 检查源码和原日志。复核原 owned supervisor 的实际调用接口，没有重新运行其进程组回归，也没有重新运行这 13 项检查。执行过的独立操作仅为标准库文件散列、ZIP 成员字节比较与 AST 解析；未导入科学模块、执行 bootstrap、调用远端工具或加载模型。

| 固定对象 | 身份与实际复核 |
|---|---|
| `SOURCE_FREEZE.json` | SHA `d8829335aba84d38e07fa6170b611f3b2dc25657c659ded40693a7fd3b237bcc`；15 项源逐 SHA 一致 |
| `two_token_boundary_bundle_v1.zip` | 52,633 B；SHA `dce7d599de376934abc6683ea4ecb1c144dd127867adce0c36111b206f5780d2`；16 成员逐字等当前源与 manifest |
| `LAUNCH_ARGV_TEMPLATE.json` | 6,638 B；SHA `7befce7cab5ff2bb6ae6bbe42133a00b294becf9567382bbc6e4190cdcf328b2`；解包与启动代码散列、固定路径和身份吻合 |
| `LOCAL_VALIDATION.txt` | SHA `0e8e4aa4b91a8c320bbe5ba51ffb84304d3e78e76fbd99aeeb35e63cc0d60602`；原日志 13 项通过，1.571 秒；原子进程 wall 2.709643979 秒 |
| 原 owned supervisor | SHA `cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27`，作为原字节依赖复用，没有改写其清理算法 |
| 独立静态核对结果 | `TWO_TOKEN_BOUNDARY_FINAL_STATIC_CHECKS.json`，3,385 B；SHA `2d72f261dcaf03c9c7f457b802ac00b1c4f8ccddf8d5071305827d210727f355` |

13 个作者本地检查所列 `source_sha256_before`、`source_sha256_after` 与当前文件全相同。它们涵盖小型数学对照、排序列映射、RN32 丢失 margin、实际首步失败跳过第二步、异常后的 mock 状态恢复、保护独立布尔、真实尺寸合成 panel 存储、observer kwargs、准备／调用计数差异、源码准入和标准库子进程文件上限。它们没有真实 Torch／模型输入；作者的本地解包读回也没有执行启动 bootstrap。

## 科学控制路径

数学列 `[285,0]` 与存储升序列 `[0,285]` 的换列正确：实际约束为 `[[0,a1],[a2,0]]`，两项跨 prefix 变化为零。一次 F64 直接求解、正谱／条件数门、等式残差门、一次 RN64 加法再 RN32 两行安装均保持冻结协议。没有备用伪逆、ridge、换样本、换目标、重新调门或迭代求解。实际满秩与 margin 尚无运行证据。

父阶段读取 `x || 285` 是构造输入。候选阶段第二次 greedy 调用只在第一步实际 argmax 为 285 时发生，并拼接这个实际 token；首步失败没有 teacher-forcing 作为成功验收。EOS 判断针对新生成 token。两步使用完整 prefix、显式 attention mask、position IDs、cache position，`past_key_values=None`、`use_cache=False`、`logits_to_keep=1`，不借助 KV cache 或采样处理改变预定边界。

保护前 16 行只是诊断，不作为构造成功的隐含约束。完整成功执行计划为 6 次普通前向／36 prompts／4,610 token visits；首步不符分支为 5／35／4,481；构造拒绝分支为 2／2／257。loader probes 另计。构造拒绝可以是完整协议执行并已恢复，但仍为 `target_boundary_solved=false`。

完整父身份对参数、buffers、要求的 flags 与 gradient slots 负责；候选 guard 检查两行之外的词值及状态未变。两行上下文退出后恢复，外层 core 的 `finally` 再恢复并核父完整状态。harness 在 core 完成后另核参数 SHA、来源和输入身份。这里是约定状态范围，不承诺恢复任意 Python 属性、RNG 或外部进程；被硬终止的进程也不能凭源码推定已经记录恢复成功。

## 最终 observer 与计量

新增 `model_invocations_started` 紧邻 `self.model(**arguments)` 前计数，`model_invocations_returned` 紧邻返回后计数。输入准备失败只增加观察尝试计数，不增加真实模型调用；模型内部失败增加 started 而不增加 returned；输出形状或有限值验收失败可以 returned 已增、completed 未增。正常完成时 harness 要求注册 stage 顺序、started／completed、模型 started／returned、prompt 与 token 数均一致。

失败记录保留部分实际计数，不从“计划最多 6 次”倒推已经执行 6 次。writer、构造、安装、guard 与恢复时间单列；最终序列化由 harness／launcher／outer 范围覆盖。嵌套 wall 与 CPU 不可相加为训练时间，更没有常规 BP 速度对照。

## 来源、启动与受管终态

解包入口先检查归档大小、SHA、精确成员集合与逐成员大小／SHA，只接受新目的目录和普通文件；验证完所有成员才逐项 create-only 写出。入口和归档均不接受符号链接路径。独立核对的生成代码中，解包 `expected` 字典等于部署 manifest，outer 路径、outer SHA 和 source-freeze SHA 三者与包内容一致。

启动 bootstrap 在执行 outer 前核其完整字节；outer 随后以固定 SHA 载入原 owned supervisor，核自己的注册位置、未使用的输出／监督目录、15 源 manifest、两份已安装 Transformer 源、CPU 环境资格及固定父结果身份。它调用合格 CPU interpreter 下的 stdlib launcher，launcher 再核来源后只启动一个隔离 ML 子进程。ML harness 在模块载入及真实模型处理前复核准入回执，并在完成后重核来源／输入。包内 helper 依赖集合与 launcher 的 15 个 `SOURCE_NAMES` 完全一致。

outer 继承设置 4 MiB 单文件上限，core 产物预算为 48 MiB，harness、启动回执、监督回执与两份日志单列，总新产物门为 64 MiB。完整注册 wall 预算为含 preflight 的 900 秒，使用 4 个 CPU、每进程 8 GiB 地址空间与 8 GiB 组 RSS 采样门。组 RSS 是采样值，共享页可能重复计量；它不是硬 cgroup 聚合内存限额。实际剩余磁盘与 CPU 可用性在运行前由 outer 准入，不由本地审阅预判。

原进程组算法继续保留直接子 leader 到清理结束，再进行最终 reap；受管 launcher／后代共享该终态控制。源码没有自动重试。已知失败或 unknown 都不能被额外启动掩盖；此候选使用独立新输出身份，不覆盖旧 log-probability 实验。

## 首次结果必须保留的判断

真实结果需给出固定两 prefix、Gram 谱／条件数、直接求解残差、安装后字值身份、实际逐步全词表 argmax／margin、EOS、保护漂移、完整恢复与实际计数。不能把局部满秩条件定理、13 个 mock 检查或外层协议完成直接转换成模型目标成功；也不能把这项两行 head 构造写成未知全模型权重恢复、全局最优或去中心化训练提速。
