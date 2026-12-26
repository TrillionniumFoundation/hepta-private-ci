# 外部 CE 梯度首轮资格：原始失败保留

完整 source c0afe239 的唯一首轮 exit 1。失败位于纯续跑 fixture 的日志消费者：Store.journal 的位置参数 phase 与 trial event 中同名字段冲突。原 decision 已保存，但该次接受尚未提交为 optimizer update。没有真实训练、selection 或 evaluation。

失败前已保存 1260 个完整物理原子的独立求和、30 个完整梯度比较、12 个漏链负对照比较、4 个 baseline/constraint 输入比较，以及 3 个纯搜索语义例和 4 个早拒绝。完整梯度最大 scaled error 为 8.620363429155675e-12；这些切片通过不等于整体资格通过。

实际付费工作包括 85 棵完整物理树（84 次差分 + 1 次共享双梯度基准）、1 次 Emit3 构造、8 次完整 reverse 和 1 次 baseline 输入 reverse。纯续跑前缀包含 base/gradient/trial 三次 fixture assessment、1 个 accepted decision、0 个已提交 update。全量调用计数见 ACTUAL_CALLS.json。

14,709,734 字节首轮原 ZIP 和 29,383,287 字节失败前缀已各自保存 Library 并核对 SHA/xattrs。下一次必须新源码冻结：只修日志消费者，精确核验并复用本轮已完成切片，另检未完成资格；不得重放 84 次 FD，不得把原 exit 1 改记为通过。
