# T8：在线停止保留原回溯路径，并降低实际成本

**唯一受限运行完成，独立保存结果核验通过。24/24组最终Q32参数、完整接受态序列和评估分数保持一致；实际省去1,220次native调用，完整fit CPU成本下降67.13%。**

执行前冻结：`60366fd8c451991e185c54c8b2bdc4eb9c125439`。源码锁：`04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2`。

## 实际结果

| 方法 | 候选 | 接受 | 拒绝 | Native调用 | 完整fit CPU秒 | 完整fit wall秒 |
|---|---:|---:|---:|---:|---:|---:|
| 原回溯 | 875 | 203 | 672 | 1,750 | 21.825731018 | 65.535213155 |
| 在线guard回溯 | 265 | 203 | 62 | 530 | 7.173112917 | 23.468311175 |
| 原固定门 | 200 | 176 | 24 | 400 | 5.023135563 | 16.756364633 |

成本包含首次算术helper导入、72个world曲率传播、720层二阶AD、289次guard、证明与候选/fit/成本日志的持久化，以及guard最终关闭。嵌套子成本没有重复相加。相对原回溯，native/CPU/wall分别下降69.7143%/67.1346%/64.1898%；24组逐组CPU与wall均降低。

固定门仍更便宜：guard比它多130次native调用、42.80% CPU和40.06% wall，平均评估增益仅多约7.662e-10。三臂全部24组相对初态改善；原回溯和guard平均评估增益相同，为9.237132292070119e-7，固定门为9.229470383368292e-7。相同终点带来相同评估分数，说明行为保留。

![T8 measured costs](figures/t8_online_guard_cost.png)

[SVG](figures/t8_online_guard_cost.svg)、[绘图源值](figures/T8_SOURCE_VALUES.json)、[绘图程序](plot_t8_results.py)。

## 停止定理与执行口径

在整个允许区间上，若精确实数目标满足U二阶导数不大于负μ，μ为正，则对任意可行位移d，有 U(t+d)-U(t)-αgd 不超过 (1-α)gd-μd²/2，进而不超过 (1-α)²g²/(2μ)。原Armijo接受条件使用α=1/4和ε=1e-12；G包含真实g，令M=maxabs(G)。只有9M²/(32μ)<ε严格成立时停止，等号继续。这排除全盒内任何能通过原门的候选，原规则剩余过程只能拒绝并保持参数。完整推导、原系数下界及严格类型/舍入规定见[METHOD.md](METHOD.md)。

全部μ来自当前fit真实保存的binary64系数，按原十二样本重数向下求均值；任一world不能证明正下界时继续原回溯。证明与缓存只在当前fit内有效。本次24组均取得证明，未触发fallback。停止针对原接受精度，不要求精确零梯度。

采用事前固定278001–278024、三臂72fits、每族12训练/32后生成评估世界、最多48候选，并轮换arm顺序。全部fit和证明/日志/成本完成持久化后才生成评估。新seeds仍属于同一构造目录与三点jitter支持，可以重复系数。没有重抽、替换失败族或扩大预算。HIA原生范围仍是Q32标量更新；forward/gradient在host执行。

## 独立核验与全部原件

独立80位action-expanded双偏导和Fraction实现没有导入study fit/evaluator/guard，也没有新增world、RNG、fit、native或provider调用。它核对全部2,680次整数返回、5,360个日志事件、1,340个候选、289次guard、720层曲率、1,056个world系数及3,072个评估评分引用。候选前缀按binary64位值检查，包括signed zero；所有被略后缀逐行保持终点且接受数为0。异常列表为空。

[独立中文详报与24组完整结果](local/independent/REVIEW.md)、[机器报告gzip](local/independent/saved-review-1/REVIEW_RESULT.json.gz)、[复现说明](local/independent/README_V3.md)、[原始归档](local/t8_primary_raw_results.tar.gz)、[唯一输入绑定](local/ATTEMPT_BINDING.json)。

原始归档702,173字节、51个regular members，SHA256为 `374b297519cb46ce18eda6474d6b2b8708759132511eca3b01ef54b0936fd5f7`。OUTPUT_MANIFEST覆盖其余全部成员，包括完整输入、曲线、guard/proof、native日志、源锁和原执行记录。独立报告解压后1,716,642字节，SHA256为 `e0fda8609a14ed5a05be21d55dc5d5e2d6c356f40c53a0d1847ba6d31a7e94b6`。

child exit0，源码变化0；CPU34.777690秒、launch/wait wall106.989272秒。外层children CPU36.228744秒已含inner child和launcher；加外层supervisor1.239959028秒与独立封装0.185753913秒，得到37.654456941秒的已测CPU窗口之和，没有重复加inner child。相应活动wall窗口之和107.793331956秒；到封装开始的46.369452秒审阅间隔单列。最终收据写入、窗口外封装工作、发布和收集仍在该口径之外。

独立核验自身child CPU19.188832秒、wall29.070066522秒单列。正式状态 `passed_saved_numerics_with_explicit_lifecycle_gaps` 准确保留上述尾部测量边界；科学数值与预声明主终点均通过。[封装记录](local/FINALIZATION.json)、[科学执行](local/EXECUTION.json)、[外层记录](local/outer/EXECUTION.json)、[审查执行](local/independent/saved-review-1/EXECUTION.json)。

## 对七细胞开发的具体意义

这项工作把停止推导变成了可执行、可独立审计、实际更省成本的学习内核控制规则。下一步应把同样的目标/数据/参数版本绑定和全成本记账接到真实MEM/PRED候选学习路径，并继续完成原owner/provider接线、普通请求的评价—采用—cold-next-use闭环和完整HIA数值ABI。当前结果只覆盖已知有限模型；没有新增Agentd生产采用，也不代替独立真实任务或改进器自身演化的检验。
