# 既有 IV 结果向 HIA 迁移的有限合同

## 范围与不可变输入

这是既有结果的实现一致性回放。原研究的 `FIT_SEAL`、完整结果、协议及最终工件索引均由新协议记录其既有 SHA256。原 8 次成功 fit 回执逐一绑定 seed、source、成功状态与 `SEED_RESULT`；每个 seed 必须具有原序列全部四个 amplitude 的 case index。32 个 case 必须完整恢复，不得只挑拟合好的案例。

每个 case 的原八文件 capsule 全部核字节；真正进入新估计器的只有原 `OBSERVATIONS.json` 中的 H/Z/T/U。不会读取原 `CLEAN_AND_SIGNS` 内容，不会导入原数据生成器、host IV 求解器、评价或预测实现。原始成功结果只用于固定来源与状态，不计算新指标。

新 source 增添单独的 W=(Ux,Uy) 两项，实际 drive U 完全保留。这个选择只复现原实验已有的外生驱动条件；不能推出在线 CTRL 的 U 总能作为有效工具变量。

## 输出对等

主核实际计算 A/B/C/E/Q、D=A²+B² 以及两分子，并执行准确的有符号宽整数舍入。宿主把原 `MODELS.json` 中已经存在的十进制统计量与 `instrument_u_host.bin` 机械编码为新 ABI 的 240 字节预期记录。此编码不重新累计 moment、不重新求解、也不将预期结果送入 native。

每次实际 f0 输入固定为三个互不重叠的 owned buffers：原观察的新 26 字节编码、原 prior 的 16 字节 workspace、240 字节 0xa5 输出。候选要求 240 字节完全相同，包括版本、status、count、各符号、12-limb magnitude、能量和系数。若原 host 为 HOLD，要求 native 返回 0 且所有缓冲区原样保留，不能解码未写输出。informative `unchanged` 仍是数值候选，不能称为采纳或学习进展。

## 来源、失败与成本

入口先以纯标准库核外部 migration manifest 与全部八源，再执行其刚核过的 helper bytes。所有 32 个旧 case 先完整恢复，随后核已资格的 14 源、build、实际 .so 和原资格工件，最后从核过的 runtime bytes 建立唯一 module。不存在额外搜索路径或旧缓存的项目模块导入。

每次 native 调用的原始输入、输出、相邻 canary、意图、返回、实际间隔均由已资格的 transport 保留。新 runner 另记原 case pin、输入 pin、完整输出对比、host 恢复/编码工作和全进程成本。`completed_input_rows` 与真正进入候选 fold 的行分别计数，旧研究与旧资格成本仍是已付历史工作。新增最多 32 次迁移调用和 4,096 行呈现；新增 teacher、rollout、科学样本、host fit、采纳均为 0。

任何恢复、调用、对比或后验来源检查失败都保留原失败，停止之后的调用，不自动重试。返回已经发生但日志失败不能标作未执行；没有完整终态的硬中断保持 unknown。最终无论成功失败，都重核全部已消费输入和其快照、迁移八源，以及实际 helper/native module 来源。统计意义仍是原来的 8 个 seed 单位；重放不会将其增为 16 或 40。

本合同只解决原 32-case IV 数值实现迁移。它不证明新数据上的优势、未知噪声稳健性、工具变量正交性、owner admission、七功能细胞的综合学习或 RSI。
