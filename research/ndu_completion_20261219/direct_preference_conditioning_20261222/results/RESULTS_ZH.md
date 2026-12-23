# 134 参数 direct preference conditioning：实际有限资格

固定源码发布和完整回读后，唯一资格实际成功：外部 H exit 0、内层 Popen.wait 与 kernel terminal 均 0，6 条 Owner 事件最终 ECHILD、observed 为空；stdout/stderr 完整双 EOF。没有自动重试、旧模型重跑或优化更新。

本次覆盖 **840 坐标差分 + 54 物理初态方向差分 = 894**。前者包括全部 134 参数、5 个输入和 u0，三个固定输入、两个预定步长；后者为三个 cell 的 boundary/active/refractory 方向。容差未改，全部 7362 条原记录以 gzip 逐字保留。完整原件有 45 文件、4,863,888 B；压缩归档回读和全部成员 SHA 均通过。

| 差分类别 | 次数 | 最大绝对差 | 最大 scaled 差 |
|---|---:|---:|---:|
| 参数、输入与 u0 坐标 | 840 | 6.326281892134262e-11 | 2.108091720104e-05 |
| 物理初态方向 | 54 | 4.5174036386597116e-11 | 1.1711030523968343e-05 |

Scaled 差按 `abs(FD-analytic)/(3e-6+3e-4*max(abs(FD),abs(analytic)))` 展示，接受门为不超过 1；它不是无条件相对误差。此处只处理已保存差分数值，未重算 forward。

三个零 v 面全部通过：完整旧共同字段、原参数字节、形状和声明的 profile/extras 差异按冻结协议检查；新 v 梯度单独对照 `u0*logits_bar`，不能由 v=0 推成该梯度为零。三面的数值比较最大绝对差均为 0。另完成 4 个同输入/相反 u0 的 aliasing forward 和 1 个共同 v 偏移 forward。

| 固定病例 | u0 | 内部 affine J | 固定 0.5 外部 G | 同费用外部收益 |
|---|---:|---:|---:|---:|
| 0 | 0.25 | 0.6842257358537278 | 0.9752137284391623 | 0.6849073321464101 |
| 1 | -0.35 | 0.6853828531363585 | 0.9751797086038807 | 0.6844374056088498 |
| 2 | 0 | 0.6847294552800303 | 0.975227384580585 | 0.684732783936873 |

新程序在原 131 参数上加入三维 `actor.preference`，使根部 logits 为 `W f + b + v*u0`。它仍只在根部用一次 softmax 选择 joint / 先 0 后 1 / 先 1 后 0 三条完整路线，续步补缺失输出是预设动作；五个形成控制随特征和偏好变化。该资格不是中间状态重新选择生成、精修、停止的多步 Bellman 策略闭合，也不是“完整状态”或自然全模态接口。

实际完成 1799 forward、6 reverse、5397 个 body 步；计入全部资格与附加面对照，不把日志处理称为推理。科学 main 22.5633321988862 秒，封套到 RESULT 22.784586971858516 秒，二者重叠，不能相加；也不是内核 benchmark。此阶段训练更新为 0，三个固定数值只验证有限实现，不证明训练收益或全局最优。运行费用为该 affine profile 声明的效用率，和实测计算工作分开报告。

## 固定来源

- [科学与 freeze 的发布快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/434de42c590092439881b25943cf6370f59c5c9d/research/ndu_completion_20261219/direct_preference_conditioning_20261222)
- [执行冻结快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cf4632c59f0a8f9fb1daf5990f4d062f6b3e72c9/research/ndu_completion_20261219/direct_preference_conditioning_20261222/execution)
- 科学 freeze SHA256：`f02fb7f602938b6bc70a357f4df212c937997c4736135c02dcb49ae4eb7434e4`。
- 执行 freeze SHA256：`b38b71651ba4847d8dbb751567447bb3b3be1d68257c527a3e85d0a554b82914`。

两份原 RESULT 和三份原清单保持原字节；公开实际退出为去 job 身份的投影，完整 H 原回包、私有路径和归档另外保留。公开目录不包含私有凭据或 nonce。全部数值与失败范围按既定协议报告，不从有限资格外推真实任务质量。
