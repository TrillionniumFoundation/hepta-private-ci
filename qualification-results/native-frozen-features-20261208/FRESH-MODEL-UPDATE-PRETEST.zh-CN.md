# 新读出阶段四：实际 ModelUpdate 接线（PRETEST）

新 `train_fresh_goal_error_v1` 只接受上一阶段不可从外部构造的实际 Dataset、原 Memory consumer、实际 registry 管理员和全新 create-only attempt。它保存完整初始 root、训练行、所有原始来源和参数计划后，由原 Memory owner 创建精确 Replay grant。

进入真实 live source scope 后才创建具体新 ModelUpdate lease，其 binding 包含原 Dataset/root/完整 intent 摘要，operation class 与旧模型、计数更新、工具目标均分开。既有 `dispatch_authority_lease_with_witness` 在实际 registry 锁内持久化原 ADMITTED，再释放该锁。数值计算开始及每个梯度步仍重新检查真实 Memory、Dataset、签名角色和 ModelUpdate。没有新 subprocess、旧程序执行或 Qwen forward。

数值返回和 ModelUpdate/Dataset/Memory 各自 postcheck 分开保存。即使期限届满或来源随后撤回，已经返回的完整参数仍可作为 `UNADMITTED-READOUT.bin` 历史记录保存；这个文件不写 CURRENT、不发布 Artifact、不允许下一次使用。未完成 attempt 不能重新进入拟合，不能把失败 postcheck 解释为数值步骤未发生。

此阶段只实现首代 authored-root 的新读出。后续迭代不能把旧 candidate 重新叫 authored root；需要真正 Artifact predecessor/current/source 关系。新的 signature、权限和 source scope 全部未在本阶段实际执行。Rust gate、真实原生 Dataset/梯度训练、Artifact 发布、未来独立评价和采用仍需后续实际证明。

training code digest 显式承诺九份 readout/source 接缝源文件的长度分帧字节，不声称同时固定全部 Rust 依赖、操作系统或 Python/Torch 核心二进制。那些实现身份由整个原生运行 epoch 的记录另外说明。
