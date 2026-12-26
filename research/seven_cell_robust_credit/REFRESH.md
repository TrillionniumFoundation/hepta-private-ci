# 12 月 25 日晚的仓库复核

美东时间。固定[主干 e97eadd7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e97eadd75d6da5222614c97b18b021cb025544c8)，本研究分支取 [b9b25c5d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b9b25c5d91af603967b634aac2939d7f8f11054e)。其他分支持续变动。以下每次清点都保留分支表摘要，不能把不同时间的证据当作同一可启动产品。

## 三次主干核对

| 主干 | 文件路径 | 去重对象 | 按路径字节 | 相对上一次 |
|---|---:|---:|---:|---|
| [5bb826a4](main_inventory.json) | 18,918 | 18,199 | 320,557,735 | 增加 592 个 WSP 文件 |
| [eceb20bd](inventory_late.json) | 19,408 | 18,606 | 326,733,082 | 增加 490 个、修改 2 个，均为两条 WSP 研究线 |
| [e97eadd7](nlu_refresh.json) | 19,467 | 18,665 | 327,323,273 | 增加 59 个、修改 4 个，都在同一 WSP 目录 |

主干三次都逐对象读取并核对 Git 内容标识。最新主干去重 322,491,733 字节，6,970 个 Rust 路径和 23 个 HIA 路径。后两次增量分别解析 188 和 3 份 Python、210 和 46 份 JSON。后两次均未变更生产入口。

两轮对[第一次分支表](tree_survey.json)及[本次分支表](tree_nlu.json)各计 5,903 个分支头、5,899 个不同提交、5,863 棵根树。第二次 9 个头移动，遍历 95,414 个目录对象、327,627 个不同叶对象标识，跳过子模块所指目标。5,900 个头有 Rust，536 个有 HIA。两次[第一轮](coexist_late.json)和[第二轮](coexist_nlu.json)指定十个路径的交集都是零，时间核与记忆信用同在一个头，预测读出与学习归属同在三个头。只论路径，不代表同等功能无法另行实现。按服务关键词命中 22 个路径、24 种路径与内容组合，不能据此认定已跑完原服务验收。

[首轮专题复核](tracks.json)抽取六个移动头的指定研究子树。共 3,888 个源码或文档路径，3,508 个不同对象，17,946,595 字节。第二轮逐份核对九个移动头增量中的指定源码文档与 CI 文件，总计 477 个路径（含本分支与主干），集成分支单独比对 Rust 的前后版本。目录遍历、读取内容、语义分析和重新执行结果分别计量。不追溯已撤回的原件，不复制私有档案，见[说明](../PRIVACY_REDACTION_NOTICE_20261224.md)。

## 对七类细胞判断有实质影响的变化

下表为对已提交上游记录的审读，本分支自己的复现实验另列在[总览](README.md)。

| 相关职责 | 本轮看到的可定位证据 | 对下一步的影响 |
|---|---|---|
| LEARN、VERIFY | [WSP 的 Rust MCP 事务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/runtime_actual_q3/RUST_MCP_TRANSACTION_RESULTS.zh.md)真实改写两个权重位置，拒绝后恢复 9,988 字节。第二控制器复用同一请求。[偏置 v5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/BIAS3_V5_RESULTS.zh.md)在 16 个选择世界选到同一 1/64 步长，64 个新世界两种分布的均值和原目标都下降 | 复用返回原始字节的逆操作及冷启动去重。保留拒绝和恢复，仍要证明采用后有收益 |
| ACT、MEM | [Rust 集成头](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e86d62ba15f225bd641629e513cddc03db2dd4d8)相对前一次有 43 处路径变化。8 个 Rust 文件涉及测试、测试模块挂载、模糊测试入口或一处注释 | 没有据此把普通任务的学习和恢复上调为完成。没有合并或改写该集成分支 |
| PRED、CTRL | [门槛研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4462018edaecb40c7bff13aecd52b2e09747fce/research/cell_utility/utility_accounting/THRESHOLDS.md)的 Brier 下降，阈值 0.9 时三个面板相对 Adam 动作损失都上升，0.5 时都下降。[自适应共享](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ad630654a3f4190a57d6eb0a1a7d7dc6a239f8b1/research/cell_utility/neuro_joint/cohort/adaptive/README.md)超过纯本地，但相对退火基线 test Brier 只低 0.000071 | 增生条件直接看最终动作、费用和漏报。保留简单退火、固定全局和全本地三个对照 |
| PERC、MEM | [双边界可逆层](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3c1158e27ed4c1bcd0544e224e3aa98e2a85e66/tools/hcsn/paired_renewal_20261225/active/REVERSIBLE_ZH.md)有两帧连续输入的反向重建。[声音留存](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a3c1158e27ed4c1bcd0544e224e3aa98e2a85e66/tools/hcsn/paired_renewal_20261225/active/VOICE_ZH.md)没有候选同时通过五种次序 | 为重建状态和识别正确率各立指标，实测登记次序影响与遗忘 |
| LEARN、PRED | [批量求目标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/README.md)新旧两法均只有 2/6 达到优化间隙。[多模态控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/98ebcc799e1529200cc639747f1072142a712b3f/experiments/multimodal_output_portfolio/METHOD_STATE_20261225_ZH.md)仍然使用完整输出头梯度 | 单核提速、收敛资格与全模型改进分开报告。不能据此取消反向传播 |
| PERC、CTRL | [CREMA-D](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cf7302233b99bb39030c72cceca17e849d8bf3c/experiments/multimodal_output_portfolio/adaptive_codec_f0f51c/external/RESULTS_ZH.md)上的固定共享提升视觉质量却降低净效用。两个动态对照的区间均跨零 | 用不同数据源重估付费观测，保留全读、全不读和简单条件购买 |
| ACT、VERIFY | [同权批量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4462018edaecb40c7bff13aecd52b2e09747fce/research/cell_utility/hia_online/rn64/packed/README.md)对 62,950 个状态将 377,700 次原生调用降到 1,048 次，进程端和原生端速度变化方向不同。[HIA 奖励链复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf97d133ec6a449371c42abce9ad48cecd241df3/research/ndu_completion_20261219/at_q52_hia_control_20261222/generator_binding_v2/actual_independent_review_v1/HIA_V2_ACTUAL_REVIEW_ZH.md)检查 618 条 native 返回等 | 对应用端和内核各自计时，完整执行仍需观察真实任务确认与重启 |

[其他分支的更早内容清点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cf7302233b99bb39030c72cceca17e849d8bf3c/experiments/multimodal_output_portfolio/adaptive_codec_f0f51c/SNAPSHOT_ZH.md)报告其 5,902 个头下读取了 323,667 个对象。那份索引与本次分支表时间不同，不能替代此处的逐对象审计。
