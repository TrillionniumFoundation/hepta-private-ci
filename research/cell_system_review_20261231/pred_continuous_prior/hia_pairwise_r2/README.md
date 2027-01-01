# Gaussian pairwise R2：源码与当前编译证据

本目录保留不同执行身份的编译记录。固定 Core 源为 62,859 B，SHA-256 `a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510`。本轮独立复核的实际结果见 [COMPILER_RESULT_R2_ZH.md](COMPILER_RESULT_R2_ZH.md) 和 [PUBLIC_COMPILER_RESULT_R2.json](PUBLIC_COMPILER_RESULT_R2.json)：assembly 6、verifier 14、emit 2、compile 1 次成功返回，46 条方法事件，两次 linker 返回 0，ELF 67,816 B。完整原输出归档为 77,169 B，SHA-256 `e06871a4df06930bc0deeca54691ae6d7ba84e53ec8f5fe8c404890781faa3a2`。

仓库另有 `COMPILER_ONLY_R2.json` 所描述的独立执行，记录 verifier 12 次和一次 R1 负对照。两份报告具有相同的 Core 与 ELF 哈希，但执行次数、计时截点、原始归档和操作身份不同。本轮没有把它们合为一次运行，也没有重放另一份作业。本轮的独立保存数据核对另见 [ROOT_SAVED_ARTIFACT_REVIEW.json](ROOT_SAVED_ARTIFACT_REVIEW.json)。

## 可复用实现

根目录的 reference、profile、dispatcher、generator 与相邻已有发布逐字相同，新增 `pack_model.py` 使用显式 R2 selection 与完整源身份。完整 19 文件源码冻结快照位于 [frozen_source](frozen_source/)，其中 README、清单和静态计数的零执行状态是冻结时的历史事实；后来的编译结果以上述独立报告为准。快照中的原 publication prefix 是当时的预定路径，当前保存位置以本说明和本次交付索引为准。

固定图保留 16 个函数、147 个基本块和 1,159 条指令与终结符；60 个 `_ =` 只修复无输出操作的汇编语法。原最小正规数舍入边界、确定树归约、原 marker 写入顺序与拒绝路径保持。

## 当前完成范围

正式 verifier 确认该图的 typed closed SSA、线性资源和借用来源检查；当前结果是编译及链接资格。8 个 Core 隐式标量参考入口与 2 个 ELF 动态导出分别记录。ELF 只有 `gp_seed`、`gp_step`，借用缓冲声明均为 17,584 B。

本轮 VM、native 数值调用、模型 packing/forward、service、owner 和采用均为 0。下一数值面板需要验证真实 Core 除法、seed/step、拒绝不写入与完整实际返回帧；静态 tick 上界、编译成功和共享 ELF 哈希不能替代这些执行。offset 136 是本步观察前预测，T=64 后的下一观察预测仍需独立算子。
