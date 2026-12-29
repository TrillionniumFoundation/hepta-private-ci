# Typed Cell 更新提案：实现及实际验证

## 已完成的范围

`propose_cell_update<K: CellKernelV1>` 现接收同一内核类型的 `CellDefinitionV1<K>` 和 `CellStateOwnerV1<K>`。生产变化仅为关联trait导入和函数签名；函数体保持原字节，原有scope、definition、frontier、writer epoch、generation、mask、数据及步骤／时间／内存预算检查均保持。默认Sparse调用仍能推断类型。

新增三项真实文件journal测试分别覆盖普通Temporal V2、Prediction/Predictor角色绑定V2，以及同journal的Sparse/V1/V2混合实例。五个上下文各执行43项矩阵，另有一次跨分区检查，总计216次提案API调用；包括合法Candidate／NoUpdate、非法请求、definition漂移、非法候选和拒绝带authority位的wire输入。完整状态、Q61低位、journal header/head/witness/length/health、journal及witness字节均作前后比较，并在drop／重开后复核。模型与encoder调用数不因提案而增长。

这些测试的learner返回预设候选，不执行实际参数训练或采用。authority类型在安全Rust中不能构造授予权限的值；wire负例验证反序列化拒绝，不声称执行了不可构造的post-candidate `grants_any=true` 分支。既有learner后CAS检查的范围仍是scope／definition／frontier／writer epoch，没有扩张为任意并发改动的完整snapshot回滚保证。

原始实现范围及测试前身份见 [TYPED_UPDATE_IMPLEMENTATION.md](../validation/TYPED_UPDATE_IMPLEMENTATION.md)，独立静态审阅见 [REVIEW.md](REVIEW.md)。两者保持各自执行前／源级范围；本文件记录后续真实执行。

## 执行及源码身份

基准为已发布HIA阶段 `cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7` 的Rust源。ROG隔离工作区在应用候选前核对46个baseline身份；测试和消费者编译期间三个候选文件逐字节不变。实际HeptaRuntime job为 `1a2c102406c-49c7-13cc1`，未复用旧运行。

| 阶段 | 结果 | 命令耗时 |
|---|---|---:|
| `just test -p codex-hepta-neuron --locked --retries 0` | **366通过，0失败，0跳过**，7个测试二进制；runner报告7.232秒 | 15.834秒 |
| Agentd、infer-worker-host、intelligence三个消费者 `cargo check --all-targets --locked` | 退出码0 | 149.466秒 |
| `just fix -p codex-hepta-neuron --locked` | 退出码0 | 9.104秒 |
| `just fmt` | 退出码0 | 0.556秒 |

durable process最终为succeeded／exit 0，输出完整、持久且terminal publication已确认，见 [PROCESS_STATUS.json](PROCESS_STATUS.json)。第一次启动请求以相对命令名 `python3` 被API拒绝，未创建job；改为绝对路径 `/usr/bin/python3` 后才形成上述唯一实际job。两次启动回执均保存在 [LAUNCH.json](LAUNCH.json)，没有将API拒绝当作测试失败或额外执行。

源码集合身份按路径排序后连接 `path + NUL + lowercase SHA256 + LF` 计算：

| 集合 | SHA-256 |
|---|---|
| 实际测试集合 | 25a82a189bf8fc2ff66bc7669c4da0815f7ffb1f91ea76c2f65030dd5a4d7193 |
| fix/fmt后交付集合 | c85e07df74347fa6384b0c0ee9c028b4a2e65d50a178718697da4d4ac4b5ce03 |

fix/fmt只改变新增测试文件的import布局、换行及缩进；生产文件和模块挂载文件不变，无本阶段范围外Rust文件改动。已逐hunk核对 [FORMATTING.diff](FORMATTING.diff)，未见语义变化。最终新增测试文件416行；遵循仓库AGENTS，本阶段fix/fmt后没有重跑测试。

具体命令、源码前后身份与完整计数见 [VALIDATION_RESULT.json](VALIDATION_RESULT.json)、[TESTED_SOURCE.json](TESTED_SOURCE.json) 和 [FINAL_SOURCE.json](FINAL_SOURCE.json)。八份stdout/stderr均保留gzip公开版，仅替换测试checkout路径与operator home前缀；原始／公开字节数及SHA分别见 [LOG_MANIFEST.json](LOG_MANIFEST.json)。

传输bundle为62,477字节，SHA-256为 `bae86dc126cb8a96654843ec8477981b38c27ff847d766b63285d22e471651bb`；解压JSON的SHA-256为 `cb708f14601fabc920db0b2e6fe1534e11b8f1595febacbdc506f33dd9ab99fd`。单次有界binary read取得完整bundle并核对摘要，见 [COLLECTION.json](COLLECTION.json)。

## 关闭范围

本阶段关闭异质Cell进入统一更新提案API的类型限制，并保留既有提案不直接改写owner状态或授予权限的合同。此前typed历史读取已关闭；二者合起来允许已接纳内核读取原类型历史并提出同类型候选。

真实learner、参数与状态schema迁移、制品身份、独立评价、采用／保持、下一次消费及冷恢复仍需各自闭合。366项是这一固定源码阶段的目标crate回归；不与472、348、361、363相加，不代表全workspace、HIA native执行、一般RSI或七族自然任务能力通过。
