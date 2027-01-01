# Q29 原生有限矩库：唯一实际与只读独审

本包保存一次独立原生实际执行。4 个固定联合初始律，每律完整消费同一个 1446 策略树 F32 矩库；目标是完整终值律的 F=mean−(sqrt(1+variance)−1)/10。没有真实 Pocket checkpoint、训练或交易数据。

原工具 chunk9102db / exit0；外层0.4796333539998159秒，worker从body入口0.29437729400160606秒；原进程CPU user0.195014 + system0.150336秒（包含body计时外的启动开销），maxrss30408KiB。外层受已绑定 GNU timeout35秒/2秒与原CPU25秒、AS256MiB、单核约束。原Colab stage0只具备源码分块写入能力，其launch/retirement仍UNKNOWN，本次没有重放它。

## 实际结果

- 4次外部native调用全部返回0。
- 5784个双输出矩head；11568个mean/second F64位模式与原保存结果相同。
- 5784个整数根区间通过；每律所选项的上端严格小于所有1445替代项的下端。
- 策略编号依次为213、193、213、213；后两项初始R交换的H3案例同样选择213，不能称其观测到H0反例的相反最优动作。
- 目标差距下界分别为162902000/5368709120、51759519/5368709120、132183282/5368709120、132183282/5368709120。
- 原运行记录权重同一allocation、四次全字节未改、feature未改、output canary完整。事后独审验证回执及输出，不能再次观测已释放内存。
- 69408次F32 word decode、277632次byte load、185088次sqrt二分迭代等是由成功路径推导的计量，不冒充硬件性能计数。

## 独审

verify_q29_actual_saved_only.py只读取已保存字节和JSON。它在104个不同文件范围复核全部4个二进制输出、输入/源/实际身份、11568位比较、5784根witness、5784旧F容差区间和完整替代项。整数平方仅检查返回的root witness；没有调用sqrt/isqrt、native、dot、DP、生成器或模型。真实只读检查工具chunk931aa4 / exit0。

原始frozen_source/是完整69文件冻结包，Git树cb49dd74618bb570db0bd488dc0df6fb55e7da85。native_actual/保留21原执行文件。local_execution_v2/保留新外层、实际环境、admission和真实外部回执；local_wrapper_v1_history/保留未执行旧外层及其metadata。source_review/保留实际准入原字和两次只读元数据核对（首次python别名被严格拒绝，精确python3随后通过）。全部旧原件不改。

本结果证明这个固定有限矩库的实际F32存储消费和有号整数NDU-F比较链成立。它不证明一般递归NDU、全语言编译器、任意状态维度或完整HCSN权重编辑可行，更不证明真实端到端任务获益。生产采用0。原joint-positive native shadow质量拒绝保留，其独审另在Runtime树6a197dab5e5d6e022d9f752e52f233730755d12a；不被本包替代。

COMPLETE_ARCHIVE_MANIFEST.json逐文件绑定所有原件和独审文件。原始raw输出包含在包内，不需要重跑任何科学函数。
