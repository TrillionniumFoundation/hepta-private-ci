# 12 月 25 日第三次仓库快照与独立复价

[最初范围](../AUDIT_ZH.md) · [第二次快照](AUDIT_UPDATE_ZH.md) · [第三次清点](third_census.json) · [去重内容](third_across.json) · [逐分支差异](third_delta.json) · [清点程序](review_again.py) · [聚合数据复算](review_controls.py) · [复算结果](review_controls.json)

美东时间 05:04:56 冻结 5918 个远端分支头。[main](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026) 仍为 c85ff8b，重新扫描全部 18326 个文件或链接、311899662 字节。相关位置合计 1268，其中 30 个仅由内容命中。全头遍历 5893 个不同提交、5857 个根树、93409 个树对象，累计 86063075 个含重复路径的文件位置。2811 个头命中路径，其中 2563 个分支名未命中。仅看 HCSN 分支名会遗漏大量继承副本和其他方向的接入点。

跨分支按[既定路径及类型规则](../across.py)读取 14256 个去重源码和文档对象共 121370540 字节，较上次多 193 个对象。7490 个 Python 对象中 7488 个通过语法分析，两个失败对象身份未变。全头目录扫描、主树内容扫描与相关分支去重阅读的范围各自如上。没有对全历史逐行人工审阅，也未执行所有分支的 CI。

新分支两个，移动九个，无消失分支，含本研究此前的 f6b3805。[rewrite/hia-native](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a979c7801df8a75aad60ffa6e954742f40834e30) 关闭重命名识别后增加 5739 项、修改 89 项、删除 8 项。包括既有 HCSN 报告和实现的归档，不能以文件数推算新增的原生算子数。

## 1　将分支实验与新算子区分

[联合输出研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61199b5a875be068f58f63f08003f889c9a7afad/experiments/multimodal_output_portfolio/joint_feedback_20261224)的递归训练使用旧配对首达单元，未使用本文的[放弃权](OPTION_ZH.md)。从五个面板各 24 个模型的可选购买价格读出同一训练组内的四个版本。A 和 B 用泄漏记忆，C 和 D 用配对首达。B 和 D 使用递归训练。统一用原面板的递归价格复算。各值越大越好。

| 面板 | B−A | D−C | D−B | (D−C)−(B−A) |
|---|---:|---:|---:|---:|
| 开发 | −.000939 | −.001213 | +.000400 | −.000274 |
| 开发补充 | −.000614 | −.000934 | +.000956 | −.000320 |
| Lombard 首组 | +.000204 | −.011778 | +.007897 | −.011983 |

在这些组内，采用首达单元和采用递归训练会给出不同方向的结论。对每组 12 个有新观测的模型重算 8 种开关的全部 6 个加入次序，平均边际贡献与归档一致。Lombard 上亮度、声能、运动的贡献分别为 +.000089、−.616716、+.178316。只关掉声能的写入增量，相比全开 +.616722，相比全关 +.178410。原档逐组计数分别为 26 胜 0 负和 20 胜 6 负。前者相对全开在两个开发面板各只有 1 胜 3 负。归档未给出逐组原始轨迹，复算使用面板与模型层汇总，组内计数仅作转引。

## 2　重新计算零价格的影响

同一 84 个请求、6 个价格。按原效用 $u(z)=z-.45(\sqrt{(z-.6)^2+.35^2}-.35)$，对条件价格先变换再取平均，二分反解。相对全部拒绝，动态策略全档 +.022221，去掉零价后 +.016996。相对于按价格固定购买或放弃的策略，全档 −.004235，五个正价 +.001303。复算包括余额、观察、内容与结算分解。原研究将 504 次重放标为开发模拟请求，不能当作 504 个独立在线请求。

**新增敏感性界。** 固定每个价格内的选择和已估条件价格，令 $\delta_i=u(V_i^\mathrm{dyn})-u(V_i^\mathrm{static})$。设零价概率 $p$，其余五价等概率。由 $u'>0$，动态方案较优当且仅当
$p\delta_0+(1-p)\bar\delta_+>0$。代入 $\delta_0=-.046204$，得到 $p<\bar\delta_+/(\bar\delta_+-\delta_0)=.0392001$。若重新学习交易策略或价格影响请求内容，这个分界随之改变。等权六价下静态策略领先。

同一目录下，训练和评估各有 8 例、584 个叶节点，观测误差半径从 0 到 255。复核 24 个场景的预算、端点、保证额和原预测差。旧评估的预算策略在半径 8 时，直接照抄有 136/408 个提案无法保证，区间保护仍允许 348 项缺失内容发生改变。半径 255 时全部退回原预测。这里在交付空间逐项修改，而权重共享会让不同输入的目标相互耦合。[本次编辑试验](PRICE_WRITE_PLAN.md)另测共享约束。

## 3　近期相邻实现

- [受控 QVI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa89e977b3d6d5a5bba407cf7b32e350c504aa16/experiments/multimodal_output_portfolio/hepta_controlled_training_20261225/results/qualification_v1/qualification.json)只含三个合成上下文。用存档解析方向与中心差分重算 54 项，最大 $|a-b|/(1+|a|+|b|)$ 为 $7.573\times10^{-12}$。三步根值从 .501472 增到 .502243，归档静态候选最高 .513448。真实基准读取为零。此项支持该小模型的反传一致性，动态优势未成立。
- [原生时间信用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/befc2c876e9fdeef3b758f0727b66aa3b763e21d/research/seven_cell_robust_credit/FORECAST_HIA.md)报告 59 次反馈、12 次投影与宿主一致。接口返回宿主的提案，尚未替换学习策略。
- [参数代际与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/research/cell_system_audit_20261225/parameter_journal_next_use_v1/REPORT_ZH.md)记录 593 通过、10 跳过，随后格式修改未重测。实际读取链能用来设计新权重部署。本文没有把其它分支的测试等同于本文算子已在普通推理链部署。

运行 python3 review_controls.py 可从已取回的两个固定提交重算分支结果，摘要附在输出。清点程序使用 git ls-remote --heads 的第三次原始快照、已冻结第二次本地引用前缀和一个新的本地引用前缀，参数详见[此前说明](AUDIT_UPDATE_ZH.md)。当前远端分支仍在移动。
