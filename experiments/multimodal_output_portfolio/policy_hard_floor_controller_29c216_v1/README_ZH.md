# 固定 NDU 与训练 hard floor 的双臂策略候选

这是独立的新源码候选，未执行任何 rollout、梯度、FD、候选、DP、模型、native 或远端作业。只完成源码、AST/compile-only 和静态预算。旧 portable 实际、旧阴性结果、旧两臂参数和原建议包均保持原字。

原生成器、两层 NDU、费用、22 特征、115 参数、零初值及两臂信息消融不变。四个旧模块原字继承：`source/model.py`、`protocol.py`、`records.py`、`action_portfolio_solver.py`。旧 records 仅复用 Vector/typed codec/小文件同步工具；旧 Store、旧资源常量、旧 update、独立 bounded-logit solver、旧 exact DP 均不调用。

115词相同是同架构、名义容量的信息消融；coarse 的四个恒零输入槽不具有与 raw-aware 相同的有效可辨识自由度。两臂使用同一候选规则和最多16×2预算，但提前HOLD或首候选接受会使实际调用数不同，结果必须报告实际工作量，不能称等实际compute。

新变化集中在策略更新：完整21条停止路径的 hard-net CE 梯度，经过独立的 hard context posterior 链，与原完整 NDU 反向共同形成方向。最多16轮，每轮最多两个有限步候选。实际选择只使用同一48训练行的完整原返回：原 Armijo、严格 NDU 返回字进步、hard CE 不低于本次零初值。任何一项失败均拒绝；没有可接纳候选就保留最后可行 owner 并以 HOLD 正常完成研究。HOLD 不表示整个参数空间不可改善。

入口为 `source/entry.py`，独立安装器为 `PREPARE_SOURCE.py`。启动需要根填写真实 publication、source MF、同任务执行库存观察及显式授权。模板默认拒绝执行。原540秒/31MiB profile 不适用；完整新预算见 RESOURCE_BOUNDS_ZH.md。本文中的 caps 是已冻结的上限及静态可核推导，不是实测完成时间或内存资格。

新48验证行只在两臂训练 owner 已完整留存并冻结后构造，之前的48 evaluation已经曝光。新验证行由已见奇 parity bit patterns × 六个 `(2,2,0,0)` 计数排列组成；这些初始进度不在旧96行H≤2图内，但部分后继 raw 与旧叶端相同。它是已见输入上的新可达进度检查，不是 untouched natural/participant generalization。

本候选只给保存 binary64 指标上的训练 floor。精确实数参照的50/90 Hessian界仅用于预声明第二步 proposal；没有机器误差桥，不把64次二分/exp/log程序当光滑函数。另一个作者正在做的 word-real strict J/H 接口不属于本包，不动态替换本包实际指标。完整实际通过还需要根的唯一执行、完整normal与归档验收；AST通过不代表科学通过。
