# 最大合法射线端点：固定一次原保护与十二门验证

执行身份：bd719729-high-hazard-ray-max-endpoints-rog-v1-once。该协议是新的科学作用域，不覆盖原参数分析、v5 严格失败、旧360秒失败或任何 UNKNOWN 作业。

两份唯一 proposal 来自已完成 TRAIN-only 射线最大 halfword：HCSN 0x3c0338af，EWMA 0x3c2e248a。候选来源和原始输入闭包在 INPUT_BINDINGS.json；源、数据、ELF 和已实际观测的 ROG Python/NumPy 字节在 SOURCE_FREEZE.json。冻结本身不授权执行。ROOT 必须提供精确 SHA 的新 admission、独立最终 source review、实际 metadata-only materialization receipt 和原 ray 实际独审，且持唯一科学派发租约。

## 固定步骤

1. 新 owner 从启动即设置45秒总成功期限、47秒绝对清理期限和资源限额；核全部 freeze/readback/review/admission/environment 字节。fsync 唯一 DISPATCH_INTENT 后启动一个独立 PGID child，阻塞信号直至登记 PID；WNOWAIT 保留 leader 身份直至唯一 killpg 清理并 reap。不得重放 UNKNOWN。
2. Worker 从入口限40秒/35CPU/512MiB，30秒起不再启动新数值工作。只解码原384 TRAIN 数据及固定原parent/joint候选，核全部结构与原RMS。把两份最大合法端点候选各写一次，并在解码任何1536开发行前 fsync 选择收据。
3. 对两个新候选分别且仅一次运行原354行 guard，原错误方向两行、mu、RMS、预算4不变。任何guard不通过即本次执行失败，不更换参数、不重训。
4. 解码一个固定SHA的原1536行面板；新 seed/generator/reference/core 全部零。原 field96 ELF加载一次；每个表示在实际私有stable target上 stage后执行1536次原 C.score，逐行核精确读出与新的ideal-q充分迁移界，随后无条件 restore原parent字节。两表示总4 native调用，4个实际parent/restore探针。
5. 报告原十二门、每族parent/旧/new/强基线正确数和净变化。特权known-process Bayes单列。数值歧义和任一质量门失败都拒绝采用；正常完成的物理exit0不等于质量合格。所有正常完成都restore，生产0。
6. 末次检查全部输入/源/资格文件原字，写RESULT/完整artifact manifest并fsync。owner再次核成功计数/guard/restore，完整source closure及两个日志<=65536B。任何terminal文件里的completed不能覆盖真实外层非零exit或deadline失败。

## 限额与证据

成功固定总数和数学语义见 PROOF_ZH.md；本scope实际CPU/墙钟独立列账。child任一文件<=8MiB、全部产物<=16MiB；owner每流日志<=64KiB，元数据每件<=2MiB。成功需要真实h_process_start的47秒/CPU100%/768MiB请求和真实终态；源码自身不能证明外部参数已履行。原 uutils timeout 未被称作GNU，此实现无需timeout工具替代。

资源仍优先正常HeptaRuntime Colab/Kaggle。现有已保存资格观测为Colab evaluate超10秒UNKNOWN、Kaggle HTTP401/ready=false；不轮换账号、不复用未绑定runtime、不无限重试。该新包明确绑定已恢复ROG CPU，独立最终materialization再次核环境及完整字节；若ROOT改用任何其他host，须建立新路径/环境freeze和独审，不能沿用此资格。

## 解释边界

这是原暴露面板上的一次开发诊断，不是盲测、population证据、真实checkpoint端到端收益、传统训练胜负或NDU全局提升。只修改固定头的四个F32字，不改变encoder/Belief递推/Reset/First-Passage内核。本轮没有新的五终态消融。原数据中的所有旧消融只作历史对照，不能以静态擦除结果代替动态重放。若最大端点仍失败，不能据本轮选择新的开发最优参数；下一机制实验须另定来源、候选与信息集。
