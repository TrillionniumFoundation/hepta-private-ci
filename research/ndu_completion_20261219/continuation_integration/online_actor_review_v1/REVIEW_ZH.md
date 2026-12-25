# 在线三策略 actor 独立审查

结论：最终 `run_cloud.py` SHA256 `c26f37b00a423a82d83bca821d01e151f02e547e923b9473cff9f82cf8137a19` 与 `frozen_bundle_v2/cloud_task.py` SHA256 `02ab09e45fd80a384a30e456102179c78d181aa90378668fa5e3618a224d4902` 通过本次源码及本地合成故障路径审查。审查范围内没有剩余阻止此次在线比较执行的问题。本次没有新模型调用、远程任务、参考标签读取或 sealed test 评分。

## 源码与执行合同

`SOURCE_MANIFEST.json` 逐文件记录所审版本。独立从 GitHub 固定提交取回并验证了 96 actor 的源清单（`4e64578318ccb55bbe2b5f2a1a1d719148a93ae3`）以及 critic 推理源码（`d014fb09db7b343b37bb929e0ae13965861287e1`）；响应的 Git blob SHA1、文件 SHA256 和本地字节全部一致。96 actor 源清单的五个成员也逐一匹配。

| 审查项 | 结论及依据 |
| --- | --- |
| 模型 | Qwen/Qwen3-0.6B、revision `c1899de289a04d12100db370d81485cdf75e47ca`、float16、非训练、禁止 remote code，与 96 actor 相同。 |
| 加载器与依赖 | 从安装 pin 到完整 RAM 权重加载、GenerationConfig、EOS 和 generation settings 的连续 5,383 字节完全相同；SHA256 `8a9da816964d6b3b9bb0a794c536c7aabd6683244ec7ce5308b5de0b18fce00b`。公开权重完整大小和 SHA 校验、继承资源限制不变。 |
| Prompt | 从旧源码 AST 提取原始 prompt 表达式，针对全部 96 个 damaged inputs 和三种 previous 状态比较，共 288 次逐字节相同。精修使用该策略自己刚生成的 cleaned initial。 |
| Seed 与 sampling | 初始 seed base 2026122900、精修 base 2026123900，均加原始 packet index；temperature 0.7、top_p 0.8、top_k 20、max_new_tokens 64、do_sample true、enable_thinking false 均一致。 |
| 三条策略的新调用 | 外层循环每个 packet，内层每个 policy 都先调用 `generate_action(..., 'initial')`；没有读取旧 OUTPUTS 或复用其他策略的 initial。同一输入跨策略重置同一种子，属于共同随机数配对设计。 |
| 决策先于精修 | fresh initial 返回后调用 initial-only critic，先将 DECISIONS 完整写入、flush、fsync 文件、原子 replace，再进入 refine 分支。精修 dispatch intent 与模型调用都在其后。 |
| 轮换 | 对 64–95 共 32 个 packet，按 packet_index modulo 3 对固定三策略列表左旋。共 96 个执行槽，不按结果改变顺序。 |
| 计数及成本 | 每次模型 dispatch 前记录 attempt，CUDA 同步后记录完成及测量区间，OUTPUTS 成功写入后才标记 retained；每条 policy 汇总所有实际调用的 input/output tokens、generation wall、CUDA interval、控制时间和包含证据写入的 policy wall。总调用范围 128–160，与固定两基线及 NDU 的可选 refine 相符。 |
| 失败处理 | 没有模型调用自动重试；未同步的 dispatch 被保留为不确定物理调用，不按零成本处理。成功完成但输出保存失败的调用保留已同步状态，retained 数为零。 |
| 无测试标签输入 | bundle 仅载入 frozen actor INPUTS 中的 32 个 sealed damaged inputs、ONLINE_GATE、freeze marker 和推理源码；没有 scoring_only、TARGETS.json 或 NUMERIC_QUALITIES.json 读取路径。严格 packet key、输入 byte/hash 和原始源清单检查通过。 |
| Gate 冻结身份 | 实际 gate SHA256 `884172fe7077d7e44ed56ce828d0c2d9826078013f719293b741231768eb1447` 与 marker、bundle/plan 的身份一致；eta 1/256、budget 128、reservation 64、七维初始观测特征、同一 math.fsum 算法及严格 tie stop 均通过 admission。 |

## 已闭合的问题

初审版本 SHA256 `59c7ea8cfba6a8f1cbcc847154f3171bde82250c8971df3ea5585cb63c7855b4` 在 OUTPUTS 写入前先向内存 records 追加，最终 stdout 又以 `len(records)` 报告 retained 数。若写入失败，stdout 可能高报一条；RUN_MANIFEST 按 attempt 标志计算的计数本来正确。

最终版本把 OUTPUTS 写入置于 records 追加之前，并将终态 stdout 改为按 `attempt.output_retained` 求和。独立验证从实际最终源码提取整个 `generate_action` 函数，在无模型的本地 stub 中执行成功写入和注入 OSError 两种路径。两种路径都发生一条合成 dispatch 并完成同步，retained 分别为 1 和 0，内存 records、已保存输出与 attempt 计数一致。该初审版本没有执行云模型。

## 验证与边界

`verify_actor_contract.py` 可从当前仓库重放此次本地验证；它严格锁定最终 actor 和 bundle SHA，只抽取函数/表达式，不导入或执行整个 cloud actor。`REVIEW_RESULT.json` 记录实际通过结果，且验证了 root 的十项 `LOCAL_VERIFICATION.json` 仍绑定同一最终源码。

文件 fsync 后进行原子 replace，但未 fsync 父目录。因此审查确认正常进程执行中的写入顺序和可读性，不声称机器断电后的目录项耐久性。这里的每调用 wall/CUDA 区间是含相关主机操作的实测区间；纯 GPU kernel 时间、货币账单或无证据写入的生产服务延迟不能从这些字段直接推出。

Torch 使用 provider-installed 版本，其精确版本和设备在实际运行时记录。相同代码、权重、seed 与采样配置不保证跨不同 provider 软件栈逐 token 相同；后续回收应保留这些环境身份，并报告同 seed 下真实观测到的策略间输出差异。本次源码通过也不构成在线模型已成功执行、策略有效性或全模态方法论已成立的证据。
