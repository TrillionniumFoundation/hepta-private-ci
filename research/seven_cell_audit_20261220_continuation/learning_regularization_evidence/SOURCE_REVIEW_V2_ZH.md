# 正则化研究 V2：独立源码复审

**结论：PASS_SOURCE_REVIEW_ONLY。V1 报告中的五类执行阻断均已在 V2 源码中闭合；没有发现发布前必须继续修正的运行路径问题。这个结论只支持进入 root 的发布、完整闭包冻结和固定功能验收，不是任何新实验已通过。**

外部 readiness SHA-256：`f4d02669672a5da5cc1e3d8d662431c74e5da5270799e8c8e8e53810cf198de9`。逐一核对 17 份实际文件及长度，全部相符。没有项目 import、夹具、正式样本、拟合、校准、确认或 native 调用。另只读审了单文件纯 stdlib launcher，SHA-256 为 `fcc458c92eaf1db154dfcdd418664143ebf62063cf01a9c4efb696b64626089e`，同样未执行。

## 1. 原阶段与正式产物

原 INTENT、RESULT、源/协议身份和三项终检必须一致，同时禁止 FAILURE 残留。fit 登记检查原始 indices 顺序、case 对应、无重复与完整 24 案例覆盖。每个真实 INDEX、RECORD、模型和成本均绑定回原成功阶段，完整参数和 Adam 恢复后才准备封存。

数值阶段只写 PROPOSED 产物。主入口无论科学函数成功或出现普通异常，都执行来源、实际模块来源和已捕获上游数据的终检。全部成功后才发布正式 seal；下一阶段还要核对原阶段成功 RESULT、正式 seal 与相同 provisional 的内容。因而，seal 写出后但成功收据写出前中断，或者失败阶段留下文件，都不会被当作可消费的成功结果。

## 2. 导入映射与上游屏障

导入前检查外部源 pin、完整源文件集合、逐字节身份、无缓存、无符号链接、无已载入项目模块，并要求 fresh `python -B` 和冻结入口。终检使用显式 module-to-file 注册表，拒绝树外同名模块、未知 hepta 子模块、树内未注册别名、loader origin 与实际文件不一致。

独立按文件名检查中，唯一裸名重复是两套研究入口 `run`，V2 有意让当前 `learning_regularization/run.py` 覆盖旧 `learning_method/run.py`，并将 `__main__` 指向当前入口。没有标准库名字冲突。该检查没有运行项目模块。

calibrate 的第一批标签之前恢复完整 24 案例模型；confirm 的第一批标签之前恢复全部模型和校准 profile。上游快照包含原 fit 阶段收据、全部 fit 文件，以及相应的正式/provisional seal、校准文件和原阶段收据。成功/失败终检检查字节、大小、目录集合和 fit 阶段集合。

## 3. 失败成本与功能验收源码

每个 panel 分别记录开始、完成和不完整调用上界，旧 panel 在新 panel 生成前留存。预处理真实账本在 finally 中汇入。失败神经/ordinary 算子 receipt 只合并一次；嵌套记录明确已经包含在总额中，不完整调用上界不计为完成 MAC。

fixture 在数值操作前建立 intent，逐次保存六个拟合结果。新的受控中断源码会走真实 MEM 更新，再在 GRU `fit_step` 入口中断，检查已完成 `1287*n+24` dense MAC、一次 MEM 更新与独立的 `3187*n+556` 不完整 GRU 上界，并核 source 不变、无虚报 GRU 更新。差分每坐标以 finally 恢复参数，并逐行 flush/fsync。这里描述的是未执行的验收源码。

合成收据夹具位于 fixture 子目录，检查缺失原成功收据、失败残留、改变上游字节和未知外部项目模块等拒绝路径，不进入正式阶段登记。

## 4. 数学与设计未变

`regularized_fit.py`、`penalty_model.py`、`reg_report.py` 与已逐式审查的 V1 完全相同。固定 seed、L2 0/0.1、优化器、步数、训练信息、校准和主要统计对比未变。仍为 clip/Adam 之前的 coupled L2，实际 Jacobi/GS peer 有区别，终态完整 F 含两个参数块，完整成功 MAC 公式沿用 V1 结论。

文稿已将 gamma=0 的字节等价限定在参数和 Adam 数组，保留额外 302 终态 norm MAC；没有把未逐项计数的复制、哈希、IO 叫作完整硬件成本。两个 block trace 不构成全目标单调下降保证；ordinary warm source 仅是额外旧任务 raw 诊断。

## 5. 外层 launcher

该 launcher 只用 stdlib，先核自己的外部 SHA、源 manifest、逐文件 bytes/sha 及提供的 fit/calibration pin，然后一次调用 child `python -B`，设置明确的线程环境并限制 timeout 不超过 600 秒。intent、stdout、stderr 与 OUTCOME 为 write-once，记录子 CPU 和外层区间；不重试。源和 barrier 的输入末尾再查。完整来源和原阶段成功资格仍由内层执行链负责。

记录的 child interval 明确排除前后 source snapshot hashing，也排除最后 OUTCOME 的持久化；没有把该区间称为所有准备工作的总耗时。常规超时或 OSError 保留为失败/未完成。硬中断没有终态时仍按未知处理，不能推断零成本。

## 6. 下一步

由 root 发布并回读 V2，冻结完整依赖闭包后执行一次留痕固定功能验收。只有原阶段成功收据才允许正式案例继续。当前报告不证明质量优势、真实产品部署、通用保留或 RSI；V1 原始阻断快照和报告保持不变。
