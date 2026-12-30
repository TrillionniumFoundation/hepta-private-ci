# 第二区间的权重与执行冻结

[原始预案](SGD_PROTOCOL_ZH.md)的门槛完全保留。第一区间 2,482 段 dev 及 30 条合成题已见，所有[修订](TURN_RESOLUTION_ZH.md)均按开发处理。第二批使用官方 test 全卷和另一代理独立编写的 72 条英文合成题。分开统计，后者只测试固定末轮。两者都在本清单提交完成后首次交给模型。评测过程不训练或改权重。

## 预测方案

| 名称 | 设置 |
|---|---|
| theta | 主候选，读回表掩码 255，语义区分替换时刻，双速率记忆 |
| recent、single | 同一读出，分别用最近离散状态、单速率 |
| current、last | 主候选只看当前句、加紧前一句 |
| null、never | 全空、保留推断但不提交 |
| old | 首个正式盲测的冻结双速率版 |
| previous | 上一次 3 步编辑后的程序与 231 |
| before | 本次新增取消权重前的原语义与 247 |
| plain | 掩码 255，保留原整单取消定义 |
| base | 新语义及初始 131，仅三项预写，检验 5 步权重的净增量 |
| full | 新语义，十五项全部开启，人工强对照 |

主候选保留原协议的双速率指定，额外列出同输入离散状态，不能事后切换赢家。dev 完整重算，校验转移。指标要求依旧为服务目标全对至少 70%，非目标误触不高于 0.5%，正确时刻与提交同时命中至少 60%，误提交与错绑为零，有提交、时刻、改时正例，整项全对严格超过 current、recent、single。额外与 old、base、full 比较，检查正确转错及错转正确。已见回归不得用于宣称新来源获益。

## 72 题

- 题面 14,864 字节，SHA-256 为 `a381230d96c88e8541909e98786a605abf8307bda2b7fedf9acfde66e4496c6b`。参考 22,726 字节，SHA-256 为 `4716fc4968c535ba00aa6eaa119e212cd135c4b2f841bd043ee96f5b2d067057`。模型仅获得历史及当前句。封存后复核输入与参考的顺序。
- 远距确认、否决改时、整单撤销、转服务、只读查询、未授权草稿各 12。预先报告五项全对 / 72，误提交 / 60，末两句相同的重复组全对 / 10，另报逐字段及提交与改时各 12 例。若要求该受控集通过，须 72/72。所有 6 个三元组和 4 个二元组里的答案不同，确定性只看末两句最多 56/72，重复组全对最多 0/10。
- 语义评测完成后，再把 theta 原始顺序的五字段交给[Android 离线模拟器官](mobile_alarm_bridge_report.md)。该场景独立参考代替授权方。不得据此宣称有第三方授权、用户采用、响铃或真机效果。

## 近作与方法取舍

[Dong 等 2026 年 12 月修订稿](https://arxiv.org/abs/2612.20468)讨论写入后如何在依赖推理中使用新事实。这里将直接读回、后续绑定和受控调用分开验证，未采用文中的训练过程。[Liu 等](https://arxiv.org/abs/2601.17343)质疑通用局部性指标的有效性。这里同时核对物理参数、其他输出、逐条正确集和外部执行记录。[StableEdit](https://proceedings.mlr.press/v306/ma26f.html)分析运行归一化与正则化回归的长期稳定性，[M-ORE](https://proceedings.mlr.press/v306/li26ji.html)分离文本和视觉投影的局部性统计。当前可写域为事先指定的互异坐标。其稳定性仅由直接撤回和逐步观测支持，两文的理论保证不能转移到本实现。仅靠合成媒体输出也无法证明跨模态语义保持。

## 复跑

在研究目录下用不同的新工作目录和记录文件分别执行各阶段。test 取全卷，dev 复算只需切换分区和目录。按[原协议](SGD_PROTOCOL_ZH.md)在本机保管缓存。旧环境须已具备固定的 HIA VM。

~~~sh
python -ISB sgd_eval.py fetch --split test --cache "$CACHE"
python -ISB turn_hold.py predict "$WORK" "$CACHE" --vm "$VM" --split test > "$SEAL"
pin=$(sha256sum "$SEAL" | cut -d' ' -f1)
python -ISB turn_hold.py score "$WORK" "$CACHE" --record "$SEAL" --pin "$pin"
python -ISB turn_hold.py synthetic "$FRESH" "$TOPICS" --vm "$VM" > "$PRED"
ppin=$(sha256sum "$PRED" | cut -d' ' -f1)
python -ISB turn_hold.py summarize "$FRESH" "$REF" --record "$PRED" --pin "$ppin"
~~~
