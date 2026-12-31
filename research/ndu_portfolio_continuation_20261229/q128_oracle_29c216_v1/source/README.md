# Q4 interval oracle v1

独立实现根d09闭式Q4 own目标的Q128外向区间与三阶Taylor jet。三份新活跃源：
source/interval_core.py；
source/q4_oracle.py；
saved/verify_oracle.py。

不导入physical_model、q4_control或q4_directions。保存验证器也不导入producer/interval_core、不调用isqrt；它逐条检查原有理运算、平方见证和完整固定公式图。

所有实际槽为null。只进行源码静读和AST/JSON/字节/ZIP元数据核验；没有调用任何上述函数。源尚需根与独立peer审阅，再由另一个受审owner提供时间/CPU/AS、文件durability和完整H原件。

## 接口

producer：q4_oracle.produce_registered(original_input_bytes, put)。
put接收固定相对路径和完整bytes；需要外层独占、有界、durable写入并读回，成功后返回。函数不直接做文件或网络I/O。失败保留OracleEvaluationError.prefix与pending_name/pending_bytes，禁止自动重放。

saved：verify_oracle.verify_registered(original_input_bytes, read, file_names)。
read必须返回指定原件完整bytes；file_names必须是数学成功输出的精确47件。该验证不能代替源/实际请求/进程/归档来源准入。

输入是同一FIXED_INPUTS.original.json原字，SHA5c141e42…；只登记13theta。每点3方向加6整段jets，共45评估、270风险行、540端点isqrt上界。每个case保存所有根操作数和Q128平方见证；三阶jet系数为导数除阶乘。

中心差分误差不是启发式：全段第三系数上界M3给epsilon²*M3，epsilon仍为原1/64与1/128。直接一阶包围、FD包围、截断界和交集全部保存。主beta=1/2；原input中的beta0及补充截断/费用案例仅保留，不冒称在本oracle执行。

## 预算与边界

8192 ledger records/case；单case3MiB；完整raw输出144MiB；没有借用旧小型profile的总artifact帽。外层若另建ZIP/source/lifecycle必须额外计入。CPU/AS/wall未由本纯数学包赋予资格，future normal=null。

这是固定Q4合成目标的数值核，不是完整最优表、真实媒体模型、共享actor训练或HIA。固定mu和全部费用位置保持；未知和失败均不得补成通过。

Git API当前限额暂停，本包只在本地冻结并计算Git identity；未上传对象绝不标为已create。

