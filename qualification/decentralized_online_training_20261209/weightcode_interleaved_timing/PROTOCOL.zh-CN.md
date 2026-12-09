# 同输入、同输出的 8 次交错计时：冻结方案

状态：只准备文件，尚未获本序列执行许可，也未执行模型调用。原版单次实测 update_s 为 128.0504143126309 秒，删除死诊断候选为 151.1566130979918 秒，候选比原版慢 23.106198785360903 秒；这些旧结果永久保留，不被本序列替换。

## 目的与边界

比较同一台 desktop 上两个已固定、在既有一次重放中产出全部相同参数的程序，在同等输入、进程资源和计时范围下的成本。A 是官方原程序 b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320；B 是仅删除死诊断的候选 c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8。它不是新的任务效果实验，不增加测试集样本，不比较 BP，也不推断一般训练算法的速度。

固定顺序为 **A B B A A B B A**，不按结果改变顺序、不做热身模型调用，不重复失败，不补充替代运行。四个预注册相邻配对为 (1,2)、(3,4)、(5,6)、(7,8)，每对均计算 A/B 比值；次序相反的两对仍按 A/B 表达。

## 输入、环境与成功门槛

固定 WeightCode 源 commit 297c24db4b63c09a78d3552ac5f90865eaf95c9a、完整 tree 554c809685c73b0fad6467cc3ec28968e4b3ca67；采用已审查 helper 05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478 与 pins 24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5。每次 run_update 的非程序输入必须与实际原版 Update.record 137a8a4a1c848495cb61cd9e286a671a59ae45aa879e9cb38e06416f17e3f9de 完全相同。原版 raw delta 为 8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005。

相同 Python 3.12.3、NumPy 2.3.5、原程序解释器及 bubblewrap sandbox；实际 cgroup 4 CPU、8 GiB，nice 10，BLAS/OpenMP 4 线程。每次原始 run_update 的程序预算维持 300 秒。提议整个 durable job 外层 3600 秒；这是上限，不通过延长单次预算救回失败。安装或 import Torch、其它本任务训练、全语法 census 均不得与计时序列重叠。记录每次运行的主机 load，但不声称机器完全独占。

原始 experience 只用官方 helper 重建一次并核同一 content SHA，作为序列外的准备成本单列。八次均从同一原始 parent 独立运行，不把上一个 child 用作下一次 parent，不读取完整 heldout test。每次成功都必须同时满足：完整 child 的 keys、dtype、shape、C-order bytes 与由实际原版 delta 重建的 child 相等；canonical SHA 为 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0；恰好改变 257 个值；原始 source、HF、parent、program 和 staged inputs 不变。

## 计时与原始材料

每次仅在原始 run_update 调用前后读取同一 cgroup 的 cpu.stat，并用独立 monotonic 纳秒时钟括住该调用；原 driver Update.record 的真实 update_s 和 run.duration_s 全量保留。另存 RUSAGE_CHILDREN，但不把它误当完整进程树 CPU。source 校验、load 采集、日志写入、apply_patch 和完整 child 校验放在该 CPU/wall 区间之外。

每次保留完整 Update.record、程序输出、stdout/stderr、raw delta NPZ、派生 patch、per-tensor identity、同 child 判定和资源原始值。已知 child 用原始 delta 重建一份；八个输出可由每次各自 raw delta 重建，因此不重复存八份相同 child NPZ。完整 input/tree hashes 与零测试读取的边界一并写入结果。

普通 ProgramProblem 若带有完整已结束运行回执，记为一次失败并继续既定下一个序号；没有可核结束回执的异常或任何 source/input/parent/资源身份变化立即中止，剩余序号记为未执行。不会补跑失败或未执行序号。

## 预注册分析

逐项报告 8 个原始观测和 4 个相邻配对；只有全部 8 次均通过全部 identity 门槛时，才计算四对 A/B 的 update_s、同范围外部 run_update wall、同范围 cgroup CPU 比值及几何平均，并给出各对 A-B 秒差。比值大于 1 表示本次 A 用时/CPU 更多，比值小于 1 表示 B 更多。

四对重复计时仅描述这个固定已知工作负载；不进行无根据的总体显著性、泛化、BP 优势或去中心化训练收益宣称。不同程序中的无效诊断计算是否真的降低同范围 CPU，与主机排队造成的 wall 变化分开解释。未通过门槛、失败或中止时不计算总体速度优势，保留原始失败。
