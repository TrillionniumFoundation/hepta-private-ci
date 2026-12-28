# 四条上游研究更新和一次分支重查

美东 12 月 24 日 14:29:59 固定 [5 个变化的尖端](refs_1930_delta.json)，其中一个是本研究分支。与[前次](TIP_UPDATE_ZH.md)相比，5,905 个分支、5,879 个不同提交、5,843 棵不同根树均不变，去重后有 92,353 个树对象和 306,783 个叶对象。主干和 MEM 基线的全树内容统计重算一致。仍无分支同时出现此前定义的两个集成文件名，不能据此排除其他命名或动态图。这里覆盖各尖端的树结构、两份基线内容和重点路径，未将其计作逐行审阅全部变体和历史。

另取四条变化分支的新增与修改项，取得 194 份 Markdown 和 483 份 Python 实现或检查脚本。结合实现复核下表涉及的文档，并直接从 [6 份定版 JSON](tip_1930.json)重算关键数值关系。没有重新训练这些分支的模型。

| 角色 | 上游证据 | 本项目应如何验证 |
|---|---|---|
| PERC | [E64 联合训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/673c30b508542fdb04a3c1d2ba33816930b6ea83/experiments/multimodal_output_portfolio/joint_feedback_20261224/JOIN_ZH.md)中可训练的是 1,743,756 个参数。固定风险下从冻结到更新，整数端点差为 +0.00000401，7 胜 1 负，音频退化 | 保留原始观测、显式修补和冻结编码器三臂。对每种模态单独设退化限制 |
| MEM | [隐藏请求](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/485b2e0027682049ffa49a5a799a30f22d10fb7a/research/cell_utility/neuro_joint/student_memory/README.md)的熟悉措辞组中，当前值和一步记忆都完成 1,140/2,156，Hepta 完成 1,670，明确传四项信息完成 2,156。陌生措辞下 Hepta 仅 928，742 个错误提案、0 个未授权效果 | 固定信息量与持久字节，加入意图寄存器、当前值与检索。分开看记忆保持和措辞识别 |
| PRED | [语音量化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/90b44ee36d4c98468b3e025c84bf4c1a06801b66/tools/hcsn/hx_strip_20261224/HIA_SCORES.md)每种位宽累计 22,640 次评分，按 8、12、16 位分别发生 98、3、0 个原始分类变动，回退 2,768、195、7 次 | 保留高精度重算，计入回退费，比较动作变化和概率变化。10 组使用同一批样本，不能相加成独立人数 |
| CTRL | [最新 NDU 进度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/517b345712944415687080f44d3048153bee2919/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_ZH.md)的三组 96 维参考方向已覆盖 2,048 个约束和 24 个 F64 槽，HIA 首个仿射层有 28 项实际检查。后层和完整端点未闭合 | 线性方向、量化字值、真实端点和可执行成本依次记录，末端才可授权采用 |
| ACT | [并发方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/485b2e0027682049ffa49a5a799a30f22d10fb7a/research/cell_utility/neuro_joint/tool_parallel/README.md)的航空 59 项和零售 165 项中，16 个独立方案的并发组合均零命中。给定正确调用数后 Hepta 为 31 和 107 | 先核对调用数，再核对每个方法和参数、依赖关系、许可、提交与返回。答案给定的诊断不能当成自主决策 |
| VERIFY | [通信图筛选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/485b2e0027682049ffa49a5a799a30f22d10fb7a/research/cell_utility/neuro_joint/relay/selection/README.md)的两个入选环在独立测试只排第 6 和第 7。即使事后挑最优，损失 0.12724 和 0.12789，均高于同参数稠密模型 0.12212 | 在相同父模型与同一输入上独立重训候选，并报告事后最优上限，避免把拓扑不可达归咎于筛选 |
| LEARN | [直接编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/485b2e0027682049ffa49a5a799a30f22d10fb7a/research/cell_utility/neuro_joint/native_edit/README.md)与解析读出加反传在共同主门槛的冷启动中位时间为 76.62 与 81.77 毫秒，最慢为 204.13 与 85.84。更严门槛时中位差只有 0.92 毫秒 | 每个更新器都做同一损失的首达比较并报告尾部。只将该项列为局部正结果，仍须同费用、跨任务与下一代交换 |

在包含已锁定对象的仓库中令 `R` 指向本研究目录。第一条命令检查[清单](inventory_1930.json)并复算两棵源树。第二条仅读指定对象，在部分克隆缺件时直接终止。

```sh
python3 -B "$R/refresh_inventory.py" --1930 --sources
python3 -B "$R/tip_recheck.py" | cmp - "$R/tip_1930.json"
```
