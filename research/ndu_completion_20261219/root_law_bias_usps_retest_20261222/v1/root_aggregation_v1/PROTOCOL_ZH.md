# 新根 NDU bias 在固定 USPS 域上的全上下文根 CE 聚合

本次计算只重组已完成评估保存的条件 CE 包含区间，不运行模型或生成新叶子分数。
实际生产者 H 1a2a4e7c474-d253-161c9 已以 exit 0 完成；stdout 906 B、stderr 0 B，双 EOF，complete/durable/terminal confirmed。
生产源码发布 dc8800f76bb1dc647f7d825b28bc947e488e0394；完整生产输出 401 文件，1420650314 B。

## 固定比较

- eta=5，seeds=[7103,8207,9301]，baseline/candidate 各覆盖全部 2007 个原始 USPS test 上下文。
- 输入编号严格为 3000000 到 3002006；上下文权重统一为 1/2007，输入揭示前的混合法律。
- 对每角色先按条件 CE 区间计算 exp(-5 CE)，再平均并以 -log(.)/5 得根 CE 区间。
- 不把平均条件 CE 的增益替代根 CE；并列保留旧三门接受、root 严增/严降、两者交集以及所有原始负例计数。
- 点态增益最小/最大包络与直接根差区间取交集，只使用原保存区间。
- 精确固定 12042 次 exp 区间调用及 6 次 CE 区间调用；保存全部 6021 对上下文。

## 与已有算法的关系

analyze_usps.py 来自 cbea3ae77d96a7b8338ce6124cfb4fde50958189，唯一代码差分是固定生产者 H job ID。
references/aggregate.py 与 references/interval_math.py 逐字复用该提交既有版本；没有重新选择算法、阈值、种子、方向或输出。
INPUT_BINDINGS.json 固定全部 13 个实际生产输入文件的长度/SHA，运行前后重新检查。
SOURCE_MANIFEST.json 固定四个源码/协议成员；Git 源路径映射单列，旧 reference blob 不重复提交。

## 资源与解释

运行使用既有 CPython 3.14 标准库，isolated/no-site/no-bytecode；H 240 秒、脚本读取/聚合门 180 秒、256 MiB、CPU 100%。
不得重放原模型任务；任何 I/O/身份/计数/时限失败均完整保留，不解释为所有候选被拒。
这是 fixed_external_distribution_retest；USPS 已被此前评估观察，real_holdout_qualified=false。
根 CE 为本固定经验上下文法律上的量；不推出总体分布、未见任务、实用幅度或递归 NDU 的全局最优性。
