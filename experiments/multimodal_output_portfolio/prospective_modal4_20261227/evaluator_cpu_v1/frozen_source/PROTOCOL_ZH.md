# N7 明确 CPU 编码接口

本版本继承已发布 N7 v2r1 的科学实现和完整执行器，将上游编码器切换为独立固定的 desktop CPU F32 producer。此处新增的是源级接口，不是 28 次前向或 N7 科学阶段成功记录。旧 GPU 作业的 UNKNOWN 状态与账本保留。

## 执行语义

CPU encoder 使用固定的 EmbeddingGemma-2 资产、39 个包、11 份 Transformer 源和已审 CPU processor/model/pooling 主体。实际环境资格的完整 normal 与五份产物必须先通过，再创建单向 encoder lock。准备计划指向完整 lock；lock 不反向写入计划 identity。窗口选择 publication 必须在选择前绑定两者。

N7 的 G/R/T/S 继续在 ROG 的既定 Python 3.14.4、NumPy 和 native 环境执行。桥接、四个冻结对照方案、费用、有界输出、735/353 具名计算矩阵、评分公式和参与者权重保持原字。新的 root 与 normal key 单独记录这次执行。

实际 CPU consumer 核验完整 normal、两个完整归档、全部 source-before/after、203 captures、86 events、289 frames 和 28 对原始 F32 词。N7 只允许更换 readonly reader 的目录位置，原 normal、binding、lock 和结果字节保留。跨主机的原件路径及回读产物位置必须明确；不能用本机路径重写原记录。预选计划中的四个 pin 原件在运行主机保持同一绝对路径和相同字节。

CPU producer 以 text/image/audio/video 名称保存 embeddings；N7 明确按该顺序读取并核对 mode、输入 SHA 和两半 F32 SHA，再与四项列表式公共输入 ABI 连接。字典遍历顺序不构成模态身份。既有 GPU_INPUT_MANIFEST 是公共数据 ABI 的历史名称，不能证明本次用了 GPU。

## 结果边界

源码验证和环境资格分别记录，均不算模型前向。新的 28 次真实前向完成、全部公共词准入后才能进入 G；G 和独立 R 完成后才能提供七份 private descriptor 与 28 份目标负载，再运行 T/S。失败样本和失败阶段保留，不用其他视频替代，不重选四臂，不训练测试集。

本版本保持两个参与者簇、七个视频的既定设计，不把七段视频当作七个独立参与者。四种输出均产生；mask 仍是既有 refinement control。模型和整段标注的历史接触范围没有被清除。这里不宣称基础大模型训练已完成，也不把有限集合内的最优选择扩展为全局神经网络最优解。
