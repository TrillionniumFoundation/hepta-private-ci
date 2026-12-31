# controlled-belief 固定八例前向 roundtrip 协议 V1

状态：仅源码准备，未import/执行；实际须Root另行准入。

## 对象

forward_model.py是原tools/hcsn/controlled_belief_20261231/model.py的逐字副本（仅包内文件名不同），固定commit118762f1ce142d7b20e46d75e4a69f7a3bc25b55、blobd3e6761ef888f3d8b758759818eae2d2596ec1af。inverse.py与THEORY_ZH.md复用未引用treeae0f047cb902599ab1221415650c6daddfe96d33原blob。不得改原阈值容差1e-9、value envelope或控制投影逻辑。

独立静态peer为tree2a06a775eb6fb426fbd67fe7dc90bdfb1d859fb6。数学是已知观察律与可编辑设计成本的严格内部构造，不是更改真实外部成本或历史LLM恢复。

## 唯一固定清单

全部正例mu=.5,sigma=1,b=.75：
A:c0,p.5,T1,[0,4]；
B:同A但T2；
C:c.03125,p.375,T1,[.125,2]；
D:同C但p.625。
拒绝例分别在A上改c1、T.0625、p.75、mu0，期望ValueError。

上限8compile、4Parameters、4solve、4evaluate，四条原前向pipeline；各案例至多一次。普通单例失败留完整记录，仍可完成其余事前不同案例；没有重试同例。KeyboardInterrupt/SystemExit在main留失败后终止，不作为可继续案例异常。

## 回执与检查

保留每次完整compiler结果、Parameters/asdict、BeliefPlan/asdict、evaluate字典、逐字段绝对/相对误差、每个拒绝的type/message/traceback、尝试/返回计数与来源前后身份。非有限或不支持的返回字段会使案例失败，JSON中保留显式nonfinite标记，不放任NaN比较通过。

roundtrip误差门为1e-9*max(1,abs(expected))，只用于正常规模的这四例。原前向内部门不变。核b/T、速率、成本/effort/value、成本分解以及A/B时间缩放和C/D对称关系；这些是固定前向消费测试，不是随机路径统计或区间证明。拒绝例不调用forward。

stdout≤262144B；超过时有限failed摘要明确complete_records_retained=false。正常完整结果只有status=passed且exit0才通过。body时钟截止最终序列化之前，不等同整个进程成本；Root需另取完整CPU/wall/RSS/终态和stdout/stderr。

## 运行合同（未派发）

同目录放置冻结六文件。checker用绝对文件加载两个固定模块，先核SHA；dataclass模块在exec_module前注册sys.modules。可由Root已有环境使用python -I -B <冻结目录>/check_forward_roundtrip.py及现有timeout，未创建新wrapper。SciPy必须在原环境可用；缺依赖时保留失败、不安装或换前向。

建议沿原有限scalar资格资源：单核、CPU10/15秒、wall30秒、AS512MiB、线程环境1、stdout262144B；具体准入/实际runtime身份由Root最终决定。调用前后由Root核SOURCE_FREEZE，checker内部另核两份固定数值源。原源未改、旧suite/模型/权重/随机轨迹/云调用均0。
