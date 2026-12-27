# T7 MEMORY：完整顺序流上的快状态、慢参数与巩固

这是原 T3-MEMORY 机制缺口的有界实验实现。实验协议、任务、超参数、采用门、停止条件与统计终点必须先冻结，然后由主任务运行。准备阶段没有学习结果、native 调用或云作业。`PRECHECK.json` 只记录结构和精确有限数学资格，不能当学习证据。

## 科学问题与对照

24个新 family seeds 为277001–277024，每个完整任务流 `A→B→C→D→A→C→B→D`。公开 context 与四维特征共享方向，四任务有共同可表示、固定的 family 目标；不存在一热任务隔离，也不代表未知任务、概念漂移或表示学习。每 task32个 Train、8个 Select、32个 held-out Evaluation 查询互不重复，原始数据全部保留。

五臂是 `fixed_replay`、`reset_retrain`、`fast_only`、`fast_slow_always`、`fast_slow_guarded`。主基线 `fixed_replay` 实际用满四次当前与两次重放更新；`fast_only` 实际计算再拒绝候选，是到期／不巩固消融，不是强记忆基线。所有臂相同两个四标量 bank、同一有效函数类、同一 Train／Select／重放查询和24次native标量调用／块。快慢臂中的 F 在块边界到期是预设干预，不是生产MEM规则，也不与海马／皮层硬绑定。

巩固候选 C 从旧 W 开始，当前查询使用固定的热 teacher `W+F`，旧任务查询使用已观察 Train 标签，经过两次实际更新。采用时 `W'=C,F'=F+W−C`，逐坐标验证热模型整数和相同；清 F 后单独评价慢参数。热输出恒等本身不能证明巩固成功。

主终点固定为24个 family 的最终四任务等权 durable Evaluation MSE，比较 `guarded−fixed_replay`，负值有利于 guarded。整个 family 配对 bootstrap10000次，seed777001；属于开发描述区间。所有其他臂、块、hot/durable矩阵、旧任务退化、0/4/8/12/16新例学习曲线、初损失／斜率／AUC及第二访学习都保留。主比较同时改变时间尺度与 teacher 目标，结论针对整套机制；不能单独归因为时间尺度。

完整数值推导、先验、门、预算和范围见 `MEMORY_DERIVATION.md`；可机器拒绝弱化配置的合同见 `PROTOCOL.json` 与 `t7_contract.py`。最终时间裕量依T5/T6既有真实成本在T7运行前预设，证据和计算见 `BUDGET_RATIONALE.json` 与 `PRE_FREEZE_COST_AMENDMENT.md`。与当前真实 MEM 模型及历史单次 split/merge 实验的关系见 `SOURCE_SCOPE.md`。历史成果不是本轮学习结果。

## 实际执行范围

复用 T5 冻结、未改的五个源／二进制文件，身份在 `REUSED_SOURCE_IDENTITIES.json`。实际 HIA ELF SHA256 为 `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`。每个梯度标量真实执行一次 Q32 `plasticity_delta`，逐次整数 oracle 对照、先 fsync intent、再执行、再 fsync validated return；未知调用禁止按零计或自动重试。前向、梯度和选择均在宿主，这不是 native neural forward。

全实验120条流、960块、5760次四标量更新、23040次native调用，6912个原始例、30720次梯度例访问；选择器共49920次例预测。η 固定1/4，当前梯度缩放1、巩固／重放缩放1/2。任意溢出、bank超界、裁剪、投影或不一致直接使此次执行失败，并保留失败和部分日志。

数据生成先写全量来源与各split。训练进程可以读到未来 Train/Select 字节，形状检查也遍历它们；数值更新只消费前缀。Evaluation 的生成及hash核对也会先接触其字节；全部120流与状态、native收据落盘、native关闭、FIT_COMMIT fsync之后才做Evaluation语义解析与评分。它是同操作者的软件时序，不是独立数据托管。后续不再训练或改方法。

每条流保留全部实际更新前后参数、精确梯度与目标、样本身份、native序号、teacher、Select结果、接受／拒绝与成本。额外候选四标量和host临时对象不隐藏在“相同bank数”里；报告实际buffer/Select字节和child峰值RSS。所有臂计算相同形状selector用于对照，但固定基线并不靠它决策，selector的额外实验成本单列。匹配数据、函数类、更新和native预算不等于匹配FLOPs、墙钟或整个产品净收益。

## 文件与冻结入口

| 文件 | 作用 |
| --- | --- |
| `memory_data.py` | 新合成数据、全流顺序、固定有界旧任务重放 |
| `memory_math.py` | 精确dyadic前向／梯度、点估计选择门和整数补偿 |
| `memory_fit.py` | 五臂真实参数更新、状态与拒绝成本 |
| `memory_assessment.py` | 全流结束后的完整Evaluation矩阵与配对比较 |
| `run_memory_t7.py` | 来源冻结验证、真实调用／完整身份预算核对、FIT_COMMIT后评估 |
| `finite_checks.py`、`preflight_structure.py` | 不运行学习/native的结构和有界精确数学资格 |
| `build_bundle.py`、`cloud_template.py.in` | 根任务审阅后冻结及受限云入口 |

只做源码包预检、不冻结也不执行：

```bash
python3 -B build_bundle.py --check
```

主任务完成审阅后才运行 `python3 -B build_bundle.py`，产生 SOURCE_LOCK、bundle和云入口。准备者不启动学习、不建立cloud job、不移动Git ref。云 child 限CPU240秒、等待wall480秒、AS1GiB、单文件32MiB；另有最多5秒清理，外层540秒、runtime profile600秒；source bundle最多64文件／1MiB、entry最多262144字节。所有已知child都经finally有界回收后再归档；若启动或回收未决，非零退出、保留原输出目录，只打包失败／来源记录，不声称仍在写入的partial文件已冻结。正常终止后才打包完整或失败partial结果，不把重跑合并成一次成功。

必须同时收集 `hepta_t7_artifacts.tar.gz` 和 `hepta_t7_archive_receipt.json`；后者也打印在launcher最终stdout，包含真实归档及launcher-through-archive CPU/wall与归档身份。它不在自己所标识的tar.gz内。

主要输出是全量原始三份数据、UPDATES／BLOCKS／STREAMS、全部 NATIVE_CALLS 与 receipt、FIT_COMMIT、EVALUATION_TABLE、ASSESSMENT_ROWS、完整bootstrap索引及SUMMARY。执行预算完整不意味着学习假设成立。即使固定基线胜出、全部门拒绝、再次学习变慢或巩固损害旧任务，结果也原样交付。
