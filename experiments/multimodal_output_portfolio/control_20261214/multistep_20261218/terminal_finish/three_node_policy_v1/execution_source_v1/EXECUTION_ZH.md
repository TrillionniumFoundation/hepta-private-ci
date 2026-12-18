# 三节点旧数据拟合：一次执行与独立读者

本执行层只消费科学冻结提交 c55224abd408692ab7335276710738d0c22290a4 的逐字节核心，以及OLD_DATA.json固定的六件旧数据。它不读新8，不执行decoder，也不改核心文件。参数、质量、时钟和5头设计均沿用科学协议；本目录在审阅冻结前不执行。

## 1. 一次运行

RUN_ONCE先独占创建execution_v1及CLAIM；已有命名空间即拒绝，失败不清理claim。固定Python3.12.16、NumPy2.3.5、BLAS1，总wall上限90秒；fit/audit两个顺序子进程各CPU30秒，因此合计CPU预算60秒；每子进程地址空间1GiB。fit内部40秒wall，audit内部35秒wall，外层另限完整作业90秒。超时只终止本wrapper拥有的子进程；清理开销仍记录，不把超预算任务标成功。

先运行run_fit，再仅在fit完整、两次solve完成且所有源身份不变时运行独立run_audit。两阶段分别保存START/DISPATCH/END和完整stdout/stderr。最终END与全文件manifest保留全部成功、失败和部分文件。没有自动重跑或改变数值容差。

## 2. 原核心不改写，第一阶段立即保全

冻结fit_heads.fit在第二次solve后才统一返回。为不在第二阶段失败时丢失第一组已求参数，fit_telemetry只用sys.setprofile观察固定solve函数的call/return事件：每次入口立即写START，成功返回立即写全部系数/残差/奇异值，再将控制自然返回原代码。它不替换函数、参数、目标或返回值，不额外调用lstsq。最多观察两次solve，finally移除hook。第二阶段失败时第一阶段产物仍存在。

训练结果包括DEVELOPMENT_LABELS、两份RIDGE_STAGE、完整FIT_CONTEXT、原始FIT_ARRAYS、POLICY、144条旧数据决定、48单元旧数据评价和TRAINING_RESULT。所有决定完成并写盘后才调用development_evaluation；这仍是已用标签训练的旧内容描述，不声称盲测。POLICY和系数SHA必须由根发布固定后，才可用于新8评分前的决定阶段。

## 3. 独立Decimal全路径检查

独立子进程禁止导入policy_math、fit_heads、policy、observables、development_data、development_quality、replay与development_evaluation，也不导入Torch。它重新读取固定旧NPZ/ZIP，独立以70位Decimal构造alpha=1/2质量、kappa=ln2/32、连续费用和总路径R。独立oracle只计算完整成本2/4/14/16的直接回报，不调用生产Bellman target函数。

| 检查种类 | 固定数量 |
|---|---:|
| 两次solve和最终系数一致 |1|
| 全部批质量 |36|
| k1子策略风险与选择 |768|
| 直接全路径训练目标 |3840|
| 独立ridge正规方程 |2|
| 当前观测、预算、风险、费用与选中回报 |144|
| 分组经验CE及全部可行常量基线 |48|
| 源、旧数据和NPZ系数绑定 |1|
| 合计 |4840|

全路径数值容差2e-12，正规方程最大分量1e-10；事前固定。风险节点不是新内容，旧数据评价不是测试集。每个检查逐行写入并fsync；全部通过或失败都保留，数值差和近似并列都记录。

独立读者使用实数定义的Decimal特征和参数检查返回浮点结果，故原点、投影向下取整及乘法顺序的舍入差按固定误差界比较，不宣称字节恒等。分数若在2倍容差内出现不同的实数/浮点代表动作，标记near_tie，同时核对真实保存的浮点分数与其实际比较决定；不改动作、不重选目标。近似并列不会被当作严格优势。

## 4. 残差与线性参数误差的关系

这里phi0=1，其他11项的绝对值不超过1。令v=(a,b)，A=mean(phi phi^T)+lambda P、lambda=0.001，有

\[
\|v\|^2\le2E(a+b\cdot z)^2+23\|b\|^2
\le23000\,v^TAv.
\]

因此A正定，ridge参数唯一；若正规方程残差为G，则相对同一固定设计/固定目标的精确解有||W-W*||_F≤23000||G||_F。独立读者计算70位残差并记录这个公式的数值代入。这里的高精度数值不是区间舍入保证，也不是新内容条件期望、head泛化或LLM权重误差界。

## 5. 执行前仍未发生的事

本包仅作AST与文件身份检查，未导入核心、未计算q、未求解参数。需要根发布执行源、协议和LAUNCH_BINDING后明确通知一次执行。之后若有数据/数值失败，保留该次事实，不调参或替换新8标签补成成功。
