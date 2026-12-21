# 已正常288诊断的限定解释

ROOT唯一正常执行了固定JS；作者只全文读已保存RESULT/SPEC，没有重算有理分解。

RESULT Git cab5e7c80805b599a73cb55ba1fb1b7bbd2fe894，806832B，SHA b950b5efb5ac15999202414267ef9cb1f1e57382bfd23b253fbadbfc7e69cc81。
SPEC Git 36ea815262b8b9a599748278b1c6f7f31bdf52d0，13746B，SHA54cdc60ff89029fe798904042d69cfa8f8ebb377817a42344e4b6e11f2a734f5。
原记录1939105 checks、84672 products、288 available、117描述组。没有模型/codec/LP或新候选。

以下小数引用ROOT既有摘要，不是作者新计算：lambda1 continuous image媒体项约8.518432e-6，概率项约-6.542133e-11，R组和约3.630001e-6；continuous audio媒体项约3.928049e-7，概率项约1.702118e-9，R组和约1.258063e-9。legacy image媒体项约8.374255e-6，概率项约-5.258494e-6；legacy video媒体项约2.592283e-6，概率项约2.062667e-6。全部288仍有64失败、16处模型预测过门但实际失败。

本轮continuous/fine64逐坐标相同。lambda1实际legacy TV有21/256，而continuous TV约1.0152e-4。不能把大legacy概率跳变归因于同一种平滑模型误差。

有限结论：

1. M/P是预定精确恒等分拆；M含全部cross term。它没有独立分辨feedback、quantization或curvature。
2. R组和小不保证每行R小或每行κ通过。连续音频的两个失败仍须逐坐标保留。
3. 改到历史保留点可更新陈旧线性化；补连续feedback可改变媒体、flow及连续actor敏感度。这两项尚待实际实验，没有效果预填。
4. 当前legacy代理仍固定锚点Hamilton计数，所以新增共享链本身不预测分配边界跳跃的离散P；不宣称修复全部legacy偏差。

冻结115 policy权重也不保证legacy law固定：flow/head改变state，仍会改变policy输入。若另研究cell限制，须直接约束实际分配所消费的概率、floors及winner/tie关系，不能用冻结权重替代。原96κ、总theta0半径、文本、三law不变；不因实际数据追加阈值或临时改14请求功能菜单。
