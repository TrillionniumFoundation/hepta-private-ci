# L2 原生梯度入口与完整 driver 独立静态审阅

## 结论与固定源码

已逐行读完三份新源，共1,848行/105,350 B，未发现阻断性源码错误。本结论没有包含尚未读到的最终INPUT、binding、WORK_BUDGET、PROCESS或部署stage合同，也没有任何执行结果。前一份KERNEL_REVIEW_ZH.md的待审入口由本附录逐项补上，原文不回写。

|文件|字节/行|SHA256|Git|
|---|---:|---|---|
|l2_restoration.py|29964/566|2a3f0158937c0173e19d2b71dd1a9cf1c26f7f61ea2b40a10dd65c177f2f79cd|542e83a7e44e3110876f9c5a929a052cbdde7fcc|
|native_gradient_reuse.py|11100/183|379480300efb9febfa79104f0f8844901391242218b7422e22ee8b7e01fc57e7|32b3f2c1b9c465a4ba8b539fac31897ecd620ad8|
|run_l2_restoration.py|64286/1099|e6849b10dd17417eecd266587cbe48734b4164b5f3d02e4b634dacc81dc2b060|0b6ebb753d6eafe05ca356eefe0d5842e24fe317|

三源均已正常create_blob并完整fetch，与实际全文阅读字节一致。无执行、import、AST、compile、H、项目测试或ref操作。

## 原件复用与实际接收schema

native入口绑定原完整677d checkpoint、原INPUT、原105件manifest、201543 B NATIVE_GRADIENTS和ROOT的正常负结果接收。ROOT_FINAL_RECEPTION的4261 B原文已全文读完；338492 B RESULT已全文件核SHA并读取所有该入口消费的顶层schema、manifest、native-preservation字段，未冒称再次完整读全部嵌套端点结果。

这些字段与入口硬编码一致：正常job 1a295956bfb-d253-1076、25288154独立checks、RESULT e0ed05a7…、原105件207845528 B、48原生文件39701904词、两轮完整哈希。入口同时保留上一接收器没有重构原native词代数、Gram、Hildreth或VJP正确性的事实；原科学状态仍NO_ACCEPTED_RESTORATION_DIRECTION、thetaF=null。不能把旧接收正常升级成旧神经导数已获独立证明。

48条记录限定原context/video/modality/C或legacy_cell顺序、原生f32le、16块连续布局和原manifest的完整文件pin。norm与compose经同一受限reader各读一遍：96次完整验证、317615232 B、1536次block SHA，声明unused的块须逐字为原全零。kernel的独立48流SHA为第三轮，driver最终READS后像为第四轮，合计635230464 B原梯度消费。没有把省掉158 MB新输出副本解释为省掉计算和读取。当前合同只有时间/实际cgroup等预算，并未给一个会被这些读取违反的虚构512 MiB总读取帽。

原生F32的实际finite检查在kernel的f32_vector，两次完整回调都保留；流式矩阵还由原文件SHA封闭。native入口不import模型、autograd、codec或旧solver；历史VJP总数与新VJP=0分开保存。

## 同一θ0、完整参数与端点冻结

新driver从同一完整θ0和原布局构造三个端点，对全部16块/827123词作独立F64乘法、加法、box4投影、F32转换。更新没有只写115词policy，也没有用from_checkpoint原requires_grad设置替代全参数写入。实际生成与之后推理都完整checkpoint往返相等。

exact_parameter_edit继续使用实际F32字；L2²按2^-298精确单位保存，准入为squared×64≤2^298，Linf和changed-word统计仍保留，名义ρ不替代舍入后范数。完整P词F64方向文件6616984 B保留，便于ROOT后续纯数据逐字接收。

三个λ=1、1/2、1/4的checkpoint/layout/edit全部先写，再写CANDIDATES_FROZEN，随后才开始第一个新actual tree。不存在看到某个候选质量后再形成其他候选或增加λ的路径。

## 原三law、96行与分区

完整old→new driver diff 3f0d5a已读；实际tree构造、保存媒体、19份text原字节检查、quality_status、structural_report、restoration_decision及参数冻结规则均未改变。删掉的compare_original_baseline及调用分支位于actual_cohort已经要求original is None的死分支；load_anchors的原baseline完整媒体、公开键、counts、target/source检查仍在，也没有因此增加基准模型重跑。

每个端点仍执行8个真实训练tree，合计24；1824 head与四种codec操作各自完整计数，216 policy节点；三law各原32κ与新增θ0非退约束，三个端点共288个门位置。某law不可用时仍保留全部对应位置，并使共同资格为false，不能删掉失败行。text必须每tree全19份实际字节等于目标且全73叶质量为1；全部5动作、domain、complete也仍检查。

结构报告在profile验算前保存。根类使用实际literal root key；全cohort child成员使用原literal child key与(context,leaf)，同时保留每context成员和Hamilton16节点计数。没有按root人为拆child alias，也不假设fine64 cell固定。CELL_EXIT与PARTITION_CHANGED只是独立算法诊断；实际96门、完整性、文本、domain、范数和真实残差下降才决定保留资格。

## 决策、失败与资源边界

固定排序是精确最大target deficit、精确总deficit、实际F32编辑平方范数、原λ顺序。NDU不参与恢复点排序，所有profile比较仍完整保存。恢复点还必须全部96非退；partial restoration可保存，但thetaF仅在选中点全部96 target通过时非空。无完整共同θF不启动双目标臂，本任务始终new objective arms=0、eval_loaded=false、无自动采用/部署。

actual builder失败保留真实调用前缀和已经产生的媒体，不伪造缺叶。profile域不可用仍在结构和quality位置中体现；整个固定菜单没完成会返回INCOMPLETE_FIXED_MENU和非零exit，不能因为已有少量候选而宣布成功。

工作180 CPU/240 wall，发布189 CPU/250 wall，RLIMIT189/190、service255，实际1GiB/零swap/CPU0/100%/nice15及固定Python3.12.3/Torch2.14.1+cpu均原样；driver64286 B仍小于65536源帽。十二源闭包、bank消费pin、旧baseline独立接收、运行时与全部输入/输出后像均要求一致。没有新HOME/CODEX_HOME覆盖。

上述是源码逻辑审查，不是时间、内存、Torch整数kernel或真实质量的运行保证。最终启动仍待ROOT读取并核对完整新INPUT/binding/PROCESS/stage与这些源码身份，且只能由ROOT发起一次真实运行。
