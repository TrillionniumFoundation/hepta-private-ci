# Stage D1：目标数据入口与真实工作量
SOURCE_BINDINGS固定原data.npz与3×(generator,actor,STEP600)共10输入；每次NPZ消费前后核其原字节。
public_x/id先解，target独立以offline_fit_target角色解；label不在拟合目标中，全部30个真实路径见证后才解码。
12次NPZ打开=public+target+label三次及九模型文件，实际unique输入10；不打开旧保存全树/新域数据。
目标与标签不能传入live row_ops/actor/定向路径；用于离线训练和完整反事实验收的成本、scope分别记录。
全模型从STEP600完整参数/缓冲门恢复，只改新64bias；全程原actor/mean/scale/偏好/18000路径预算不变。
计划3seed×512拟合行，3seed×512×2完整端点，30定向见证；总4638计算attempt。
拟合36864 Dense/84590592 MAC；完整端点1179648 Dense/1985839104 MAC；见证246 Dense/335616 MAC。
总1216758 Dense/2070765312 MAC，其中generator848064/1964581440 MAC、actor368694/106183872 MAC。
统计层0/层2真实return不单独冒充整个draft/refinement完成；attempt.complete及所有字段验证另核。
433254实际q+编译/独立节点核，其中433152端点节点和102见证节点；拟合不编译概率表。
完整证明工作：433152节点数组绑定及表一致性、3072完整q+叶律、983040分子/评分、3072净CE严格区间。
拟合983040 residual terms、98304 log和98304 log1p，192 bias rounding；nextafter实际次数单列、上限192。
完整48个32行pair卷，不筛负行，失败保partial。临时角色复制不是额外训练候选；真实解析提案恰3，optimizer step=0。
本组SOURCE ONLY，数字是固定计划；没有执行模型/拟合/完整律/评分。正式预算和实际对照由最终入口统一验证。
