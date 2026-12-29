# 有界 ratio 的 NDU 固定表控制：新可执行 SOURCE_ONLY 包

这次实现把两行五动作的行内ratio约束与四个全局质量门放入同一个精确有理LP。特殊face枚举最多113560个≤4维系统；返回原不等式的独立可核全局对偶。相同可见features合并、严格反例和ratio包含界一同实现。

入口 `source/run_qualification.py` 为固定九组26请求/22返回/4拒绝，52frame、28语义断言，成功路径9次solver、113703个primal系统。作者未执行候选、数学、exp/log、模型、FD、H；仅AST/compile与封源。Root独占实际准入/运行。

旧root LP、LR V1R1与GC/critic源码保留原字，新增代码不改任何旧实验。理论与接口明确：自由ratio概率仍非共享115词必可实现；固定表不等于全生成器训练；根旧表改善不能替代完整递归条件。质量下限是可选任务约束。

work480/close60/total540、CPU450/480、AS512MiB、raw16MiB/ZIP20MiB/外置receipt≤512KiB；这些是固定硬门，不是测得性能。源码清单和模板原件由 SOURCE_MANIFEST 绑定，actual均为空，失败不自动重跑。
