# Rust 漂移账本独立源码审阅 V1

结论：PASS_SOURCE_MATH_WITH_SCOPE。36 项人工源码/数学检查与174项身份/控制/固定调用表检查通过，未发现必修。全部28件原文保持，0 AST、编译、测试、候选或provider调用。

公开构造只能给出私有全零counts/N/u，预算与结果库存固定。advance核完整binding及全行漂移表，先接至多一条旧版本观察，再对包括未访问行在内的每行计算min(NQ,u+Na)。unknown取1并保留mask，不默认0。

每个正常radius查询从私有counts实际调用一次已审time-uniform核；不接外部可伪造statistic。账本项用ceil(u/N)向上界定，b/h只临时合并、不改变永久u。N=0和singleton不同，原Statistical标签不被误读为radius严格小于1。

固定源码计划为12测试、55主入口（19构造/21推进/15查询）、13 budget helper和12统计helper；7个搜索分支的纸面总步数89。上述是预声明和源核对，不是已执行结果。

无公开非零restore，但Clone和旧snapshot分叉仍可能；expected binding不是全局anti-rollback或持久owner。真实观察/漂移上界、跨实例失败预算、实际费用/资源、HIA接线和完整NDU改进都需外部证据。

本次独立审General新模块及接线。reviewer曾作者旧anytime依赖，旧核数学沿用ROOT/General已有审阅；四旧Rust文件逐字不变，不将自身旧源称新独审。

完整检查见INDEPENDENT_SOURCE_REVIEW_V1.json与SOURCE_IDENTITY_V1.json。所有结果为源码审阅，具体Runtime执行尚待另门。
