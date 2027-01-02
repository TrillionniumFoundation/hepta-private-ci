# Root静态源码复核

全文读取producer新增9源和reader包12源（含5共享接口），合计21个不同Python文件；另读旧once observer/launcher以及本次root集成。科学导入、调用和测试执行为0。最终文件身份另列SOURCE_FREEZE。

## 核对结论

1. 完整bytes经共同typed decoder，scope、alias、质量、simplex、floor和cP受约束。W=0明确拒绝，未定义成零平均NLL。
2. exact posterior共同分母Qg^(G+1)QB^G及最多两个alias正确；完整因子责任质量1。word仅在0..1域计算，局部R先整数求和，未漏掉K次舍入。
3. LR的余数／坐标并列次序固定；原权重重合成Cnum，每因子QcWnum；零权行保留覆盖、gate检查和null posterior。
4. 行更新为连续比例、nearest-even、可行网格夹取；不宣称离散log最优。保存误差和独立实际NLL分开验收。
5. delta=c0*m1-c1*m0及floor端点距离正确；fresh gap用reference count区间并处理跨零斜率，属于固定原floor一阶gap，非一般联合全局最优差。
6. reader无producer/word/row solver导入。exact核LR，downward核实际z误差；不认证历史执行配方或producer成本自报。
7. actual candidate token重新计算；atanh严格log在负缩放指数时交换ln2端点。reference正下降才选候选，ideal保持父。
8. producer共用core剩余预算，异常保留已完成结果；oracle独立宽预算。evidence_reserved不是完整JSON大小上界，outer仍实际限字节。

## 手算边界

producer counts为((12,52),(28,36))，candidate((3,13),(7,9))，gap11/64。kappa=1半整数向偶数，c=15/16保持父，inactive零gate行保持父。

reader首行后验(9/10,0,1/10,0)，保存(7,0,1,0)/8，L1=1/20；Qo=256给27/512 count误差上界。alias gap1/4及正收益log(5/4)和负例相符。这是纸面核算，非未记录预跑。

## 外层范围

旧observer不支持Enum且只有单Budget；本版新增无损Enum和三Budget类型、subtest失败、私有package拓扑加载，避免from-import未包装引用及dataclass身份分裂。

给定gate参考不等于Gaussian来源。37函数边界不等于每条指令。15组功能不证明真实任务质量、多运营商贡献或native PoN；Python实际预算和原生字长设计分别记账。

## Observer独立复核补充

Root与独立reviewer逐行复核修订observer。pre-call证据失败、此前失败阻断、call cap阻断均显式计数；post-return证据失败另计observer替换返回；原函数异常原样传播。cap外记录限64个边界桶和1个other桶。七条静止态等式分别核对attempt、invocation、block、原结局和实际递送结局。仅静读与AST分析，未导入或调用科学模块。
