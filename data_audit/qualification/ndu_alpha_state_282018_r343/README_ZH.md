# z / alpha 梯度实际资格

本目录保存一次完整实际执行。15 个固定 case、96 项检查全部通过；17 次候选最优控制求解、2 次直接 full evaluation、53 次独立值计算及 19 次完整 629 顶点支撑校验全部保留。

| 项目 | 最大绝对误差 |
|---|---:|
| 固定控制 z 偏导 | 1.1407541578023483e-12 |
| 固定控制 alpha 偏导 | 4.886091531375314e-13 |
| 重新优化控制后的 alpha envelope 偏导 | 5.1618581665968666e-9 |

alpha 偏导包含归一化分母的导数；端点 s=0 和 s=L 的导数为零。错误地省略分母项的消融与六类 same-forward 拒绝均保留在原始 RESULT。28 次 augmentation 中 22 次成功、6 次按预定条件拒绝。augmentation 自身没有重算 full、隐式根或控制求解。

SOURCE_BUNDLE 与 owner 的完整原文已在 experiments/multimodal_output_portfolio/multitarget_alpha_state_v1 发布。RESULT.original.json 是 Git blob f6f740cc142956ea4072a7fc01996133605f5b61 的完整原字。RUN_SUMMARY.json 保留真实 H job、请求摘要、十进制运行指纹、全部 case 计数和实测时间。远端完整 tar 的原始 pin 已记录；下载核验单独跟进。

这次完成的是固定真分布下的 z / alpha 数值微分接口资格。共享 encoder 的实际训练、严格向外舍入梯度误差界及真实多模态生成分别继续推进。该结果不声称全模态模型已经训练完成，也不把约 65 秒的科学执行时间作为跨实现性能对照。
