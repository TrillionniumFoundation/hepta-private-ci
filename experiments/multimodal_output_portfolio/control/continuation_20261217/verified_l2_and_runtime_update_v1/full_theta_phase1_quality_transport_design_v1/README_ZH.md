# 288坐标精确质量贡献诊断

本包静态写出源码、证明、可搬运输入模板和固定预算，没有执行诊断。唯一新计算是从已正常独立接收的73叶质量与三law概率得到288个两项分解、72个TV及完整失败清单。

主恒等式为ΔQ=Σp_new(q_new−q0)+Σ(p_new−p0)q0；分配项绝对值不超过baseline叶质量范围乘TV。公开分区影响递归NDU，不需要在这个线性质量恒等式中增加第三项。全部不可用坐标保留，不重新归一化，不改变原selected。

## 文件

- decompose_quality.py：标准库有理计算与5份输入的完整身份/后像检查。
- THEORY_ZH.md：分解证明、总缺口与逐坐标不回退的区别、保存proxy残差的边界。
- FIXED_MEDIA_BEHAVIOR_ZH.md：公开完美记忆条件下行为LP、共享115和三law耦合限制、canonical k/16的精确障碍。
- ARCHIVE_IDENTITIES.json：32棵树和checkpoint的canonical元数据。运行时嵌入INPUT，不额外读取该文件。
- INPUT.template.json：4份已知实际报告针，ROOT_NORMAL和完整终态仍待绑定；concrete=false。
- WORK_BUDGET.json、PROCESS_DRAFT_ZH.md：菜单、资源停止边界与Colab兼容接口。
- SCOPE.json、DELIVERY.json：静态范围与正常immutable Git全文回读。

## 当前边界

实际INPUT只读新inputs中的5份报告，另读源码与INPUT；终态完整原JSON嵌入INPUT。报告内desktop路径不打开。ROOT薄入口按官方协议定位inputs，源码不访问provider或要求Torch。

ROOT已报告原独立receiver正常运行及输出针。本包冻结时尚未生成实际可执行INPUT，没有新贡献数值。ROOT补齐原件、审核运输后独占一次执行与接收。本包不执行模型、VJP、Gram、codec、求解器、NDU逆根，不读heldout，不增加候选或目标臂。

固定媒体附录是条件性子问题设计。fine_N=2^60与legacy分母16的兼容条件排除了原严格正五动作actor下三law逐概率完全相等；这不排除三law质量门同时可行。不得宣称原目标不可行。
