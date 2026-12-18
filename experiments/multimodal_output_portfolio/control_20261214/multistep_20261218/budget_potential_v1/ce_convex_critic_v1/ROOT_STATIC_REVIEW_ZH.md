# 凸CE critic：root完整静态审阅

审阅在任何拟合、独立oracle或科学driver执行之前完成。

## 覆盖

完整阅读proper loss、固定law/features、解析Newton、独立高精度reference、Fraction曲线界、记录器、组件/拟合/策略核验、运行环境绑定、driver、数学推导、方法与once wrapper。对11份科学Python，已读取的格式化前源码逐项对应真实Ruff前后AST等价记录；最终Git/SHA与协议逐项核对。科学参数、数量、容差除source_files身份外，root逐对象比较与先前协议完全相同。最终wrapper的两项有意变化另行逐行审阅：protocol SHA更新；所有artifact hash/accounting后再次检查最终wall/fatal/source/exit/timeout。

## 数学与实施判断

1. 标量loss的独立目标为(exp(eta*(v-x))-1-eta*(v-x))/eta^2，eta=0为平方损失/2；生产gradient与curvature分别为d*exprel(eta*d)、exp(eta*d)。无截断改变目标。
2. 两动作条件完整law与设计权重明确分开，精确Fraction权重总和为1。固定线性特征与正ridge给出严格凸目标；参考独立重构每行，不调用生产loss或Newton。
3. 中性profile恰一次augmented LS；entropic profile全零开始、固定40次更新/41候选步长、无热启动或失败重试。Armijo浮点余量允许小幅非单调，不冒称精确实数收敛证明。
4. 独立70位目标微分/求根与梯度残差支持注册优化误差界；该界与拟合逼近误差、未知law统计误差不同。
5. Fraction exp/log区间有显式尾项和向外舍入；33点网格与导数上界一起覆盖整个风险区间，条件binary64误差另列。neutral声明仅eta=0。
6. 先按真实费用mask，再严格比较实际浮点分数，同分保留safe。所有真实正regret保留；没有人为零regret成功门。
7. 四profile各一次，生产系数先于独立参考保存；单profile异常保留并只推进其余预定profile。全部CASES/TRACE逐条fsync，任何异常/失败/计数不符使总结果失败。
8. 运行前绑定Python3.13.18、mpmath1.3.0和NumPy2.x兼容合同，拟合前保存实际NumPy/BLAS二进制；BLAS1、CPU60秒、AS512MiB、wall90秒保持。不得放宽继承限制。source前后与完整输出均保存。

## 范围

这是固定特征与完整已知terminal law的4head求解实验，预定329案例、599数值比较、675布尔条件。root审阅通过准许进入冻结执行准备；本审阅不表示已经运行，也不证明未知内容质量、全模态联合训练、BP替代或大模型加速。
