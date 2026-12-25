# A：新 root-law 三候选的固定 USPS 外部分布复测

来源为已完成的 root-law 训练请求：source 8b38f606ac57d838c4e7658a47cf0aa11fe87aab；H 1a2a4be86fb-d253-15e5c 实际退出 0。
本次只消费其三份已保存的 64 维 F64 bias，不重做参考梯度、凸包方向、拟合、半径或步长选择。
三 seed 7103/8207/9301 全部进入评价；训练域接受结果不作为选择过滤器。原三份 surrogate 负候选及其 USPS 负结果保持原件。
本域 2007 个 USPS 输入已经用于旧候选并公开结果，因此评价角色固定为 fixed_external_distribution_retest，real_holdout_qualified=false。
禁止称 pristine holdout、未曝光评价或总体泛化证明；禁止用本次 USPS 结果再选参数、替换候选或挑 seed。
26 个输入角色不变：原压缩件 1、producer freeze 1、原 H start/terminal 与 outer/driver/result/manifest 6、原模型 9、候选 bias/proposal/roles 9。
首末核普通单链接文件完整 SHA；原 H job/request/argv、Owner wait0/ECHILD、driver 和科学结果全部绑定。原 H 字段来自已保存工具回包，非新观察。
父 source 改为 55 件 root-law 闭包；继承的 19 件模型、law、IO/runtime 与 Owner 引用均与父对应成员逐字相同。
保存原结果里的 512 行 reference 完成与恢复、30 见证、全部参数/缓冲角色、实际 bias hex；新 proposal 不含旧 full_original_model_identity 字段，完整原身份从 MODEL_ROLES 核到实际 checkpoint，原 bias hex 另外比对。
父 BiasEdit 的 analytic_proposals 字段只是既有计数；新 producer 使用真实自动微分参考梯度，本复测不声称 BP-free。
原压缩件 1831726 B，SHA a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e；usps_inputs.py、全 2007 行顺序、ID、2×2 Fraction 转换及 checkerboard 字节不变。
“首次解码”仅指本次进程：全部三候选先通过准入，随后一次完整转换。旧训练 data.npz 与旧数值端点不读取。
目标/标签只在实际端点返回后用于指标，不能进入 live actor。全部反事实端点和 q+ 编表成本照原计划保存。
每 seed 保存所有端点 CE 区间、quality/pixel/MAC/正确率及每个负项。原三个均值门保持原名称与数值语义。
均值条件 CE 不等于均匀 2007 context 的 root CE；新 root 目标的接受须另对保存区间聚合，并联合独立 quality/pixel 门，不用 pooled 或条件均值替代。
本组只做来源、源码、AST 与字节装配；没有候选 import、数组解码或模型调用。正式 metadata/source freeze 与唯一科学请求由根按正常流程发布后派发。
