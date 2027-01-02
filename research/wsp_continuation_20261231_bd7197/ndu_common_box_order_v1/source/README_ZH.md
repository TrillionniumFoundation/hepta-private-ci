# 有限 law / 共同支付盒的 NDU 序单调条件

这是一个独立的 source-only 数学与参考代码包，未运行固定例、Fraction 判据、模型或任何科学任务。当前 Pocket consumer 源码未改。

主结果是必要且充分条件：对每个正且非确定的概率 p_i，beta * R(1-p_i) / sqrt(1+R^2 p_i(1-p_i)/Delta) <= 1。原式可转换为严格等价的有理符号判断。概率恒为零的坐标必须跳过；概率可以从正侧任意趋近零时才使用 beta*R <= 1 的极限条件。

PROOF_ZH.md 给出极端支付达到上界、临界等号、L(p) 严格递减、凸概率集合与混合区间，以及 concave 完整 log-payoff 的 hypograph 精确条件。它另给出一个解析反例：整个集合均满足盒序单调，也不能把鲁棒 NDU 最小值只查端点。

source/exact_box_monotonicity.py 只使用 stdlib Fraction，在明确输入的固定法则、有限顶点凸包或混合区间上给精确有理判据。它拒绝把自报语义布尔值当作真实任务依据，输出 actual_task_covered 始终为 false。没有 solver、平方根或浮点比较。

FIXED_CASES.json 含22个手写预期：16个合法返回、6个类型/定义域拒绝。它们尚未执行，不能称测试通过。所有示例是公开合成的固定代数对象，不含训练数据、checkpoint或标签。

后续 Root 若选择运行固定例，须另行冻结 owner、解释器与实际输入，并保存真实外层终态。本包只保存源码与拟议的有限资源界，不授予执行。既有研究项目的不可变 Git 对象作为源码持久化；任何 ref 由 Root 单独处理。

