# Joint Readout Direct001：独立只读验收

## 结论和精确来源

原单次有限研究执行的文件、源身份、阶段顺序和外部成功终态相互一致。本次验收没有导入主程序/参考程序，没有调用任何拟合、求逆或数值控制；没有重跑科学。

- 原执行包：Hepta Git blob cbad37af42f1018c6f23a9e7ea331422c1355b21，504160 B，重算 SHA256 096cad957ea8d72e8d338b5987a9243e197498572b0b4f5dde062a83c58cf3fd。
- 冻结源码包：942e651e7a64404248407cf0d3aa1ac382c6cb36，365015 B，SHA256 d99dd541c5413671a94695c41d0eff64c1a977745780fb37fafe9fe0900645b8。
- 选定 provider 绑定：7f9ad616047eed09ee23e9ae18a214c1905c69ec，唯一首跑 x230 job 1a2cf8ab6df-17916-1a8。
- 外部原终态 succeeded / exit0；automatic_retry=false，cancelled=false，timed_out=false，stdout/stderr 完整持久。此处读的是包内原工具终态，不把内部 accepted 当外部退出证据。
- 外部 argv 为 /usr/bin/python3.12 -I -B -S，绑定计划 SHA256 5f5048c874cc66aaf74930de2f0ef8f8f39f0cb58ac70f425ce3f8f489ecbac8。
- 46 原文件合计316606 B，全部字节长度/SHA256重新核对相等；31份源包成员及21份实际执行 source pins 与 before/after/plan一致。

原 DIRECT_RECEIPT.json SHA256 a6ec71def09601b68c74317a5356bd8828aa896905c95b3d4c7c71db85e2db93；主结果 cea95c25b9cb87aa05a491fd666bfc3db1de39a6a12f35450732e0e01bb07fd4；参考汇总 fd76e3c4675bcc54ab5e7914321d0c31f559329f4e52c2c4cf896931377c1dfd；最终事件 9dc4064171fe0d31e7254bab710ab63511e9608ee04501e546003ce82a7cd55b。

## 实际结果，不扩大为模型训练

18 主组全部 PASS，原程序记录299检查、34预期 typed refusals、98034受计数 helper attempts。18 参考组均 PASS，保存47个独立原行拟合、656个实际/预期值比较。主程序使用既有 LDL/逆更新/Schur；参考采用独立 GJ 与小维闭式，原主结果先封存后才导入参考。

参考 API 实际 attempted=returned：GJ143，2×2闭式15，原行 normal50，原行 objective59，原行 project62，总329，低于原cap512。143 GJ 包含每个单位向量分别求解的完整逆校验，没有向最多2 RHS的接口传入4 RHS。329是API调用数，不是底层有理运算或处理器指令。

| 主组 | 主检查 | typed拒绝 | 参考比较 | 独立fits |
| --- | ---: | ---: | ---: | ---: |
| 样本分片合并 | 61 | 0 | 34 | 2 |
| 跨Cell可辨识性 | 18 | 0 | 48 | 4 |
| 重复先验 | 3 | 0 | 24 | 2 |
| SUM/MEAN新增 | 15 | 0 | 23 | 2 |
| 流式新增/撤销 | 50 | 0 | 146 | 12 |
| MEAN删除先验 | 10 | 0 | 25 | 2 |
| 稠密Schur扩张 | 10 | 0 | 48 | 4 |
| 零收益Schur | 7 | 0 | 24 | 2 |
| 重复特征/罚项 | 8 | 1 | 38 | 3 |
| 非线性epoch | 30 | 1 | 31 | 2 |
| 线性坐标变换 | 19 | 0 | 74 | 6 |
| 块对角近似 | 7 | 0 | 14 | 1 |
| 编码目标回退 | 9 | 0 | 23 | 1 |
| 编码margin失败 | 6 | 0 | 23 | 1 |
| 编码接受 | 7 | 0 | 23 | 1 |
| 空/零权重 | 8 | 3 | 25 | 2 |
| 来源字段拒绝 | 13 | 12 | 16 | 0 |
| 资源/数值拒绝 | 18 | 17 | 17 | 0 |

这些列统计不同种类的记录，不能相加冒充新增科学实验次数。本验收的1489项只是原件身份、保存值相等、计数、边界和阶段一致性检查。

## 与跨Cell直接编辑目标有关的已保存数值

### 局部充分统计并不足以识别全局读出

两组数据的局部 G11=G22=1、B1=1、B2=0、C=25/16、Z=1相同。跨Cell Gram项分别为 +3/5 与 -3/5，唯一联合权重分别为 (500/481,-240/481) 与 (500/481,+240/481)。原局部权重同为4/5，Schur目标改善同为576/2405。原值支持“共享表示下仍需交叉块信息”，不能只合并各Cell各自的局部解。

块对角例的精确差距576/2405小于所给界576/1625；本验收比较已保存值，没有重新估计算子谱或解新系统。

### SUM和MEAN是不同的目标合同

两条同样观测下，SUM目标给2/3，MEAN目标给1/2；错误的MEAN单次rank-one做法仍得2/3，即使更新分母保持正。MEAN删除一条后正确A=2、W=1/2，漏删先验缩放的错误A=3、W=1/3。删除最后正质量时实际返回 NO_ESTIMATE_ZERO_MASS，fit=null，Z=0，没有借旧估计继续输出资格。

共同先验重复计数把2/3改为1/2；把该错误权重放回原目标，损失由2/3增至3/4，差距1/12。更多分片必须去重共同先验。

### 新Cell或新特征不等于新信息

重复完全相同特征，未调整的参数罚项可令目标1/2降至1/3；这1/6改善来自有效正则化改变。函数保持的先验修正后目标恢复1/2。不能把这个数值改善叫新增独立信息或更多用户带来的普遍收益。

非线性epoch反例保留相同旧G/B/C/Z，但变换后最优权重分别为1/2和1/5；旧统计不识别新表示。可逆线性基变换则必须同时变换统计和先验，才保留已固定目标。这里没有训练encoder，也没有一般神经算子的全局优化资格。

### 必须评价实际编码后的候选

编码目标反例：连续W=(100/201,100/201)，连续目标1/201；原已编码基线目标1/100；整数网格编码后W=(0,0)，目标1。真实返回NO_UPDATE/ENCODED_OBJECTIVE_REGRESSION。

另一例编码目标改善4/5，但输出并列、实际margin0小于保留门1/20，所以返回NO_UPDATE/ENCODED_PROTECTION_FAILURE。目标改善不能替代行为保护。

接受例W=(1/2,0)，目标从1降到1/2，保留margin恰为1/2。输出只为ELIGIBLE_RESEARCH_READOUT，production_authority=false、useful_work_qualification=false。没有把研究判定当owner采用、付款或真实有用工作。

34个 typed拒绝与两个编码NO_UPDATE属于预声明正常负控，不是科学运行崩溃。来源/前缀字段只作机械一致性检查；ownership_authenticated及model_prefix_consumption_authenticated保留false。

## 原阶段与资源边界

41事件依序为输入、完整主结果、主封存、18对参考输入/结果、参考汇总、最终结果。主封存绑定原输入和主结果全字节hash；每个参考输入中的原dataset/case与冻结JSON完全相同。所有656参考比较都重新检查 actual=expected，未仅相信passed布尔。phase记录完成、无FAILED，原条目全可读。

原资源回读：一个线程，dumpable=0，CORE=(0,0)，CPU=(30,35)s，AS=512MiB，单文件2MiB，wall45s；entry和after都符合。外部provider timeout60s、quota100%、memory512MiB另在provider绑定中，不据此宣称宿主调度成本被内部rusage覆盖。

实际 entry wall=1.066676862s；受guard墙钟=1.066364727s。RUSAGE_SELF记录 user1.051984s、system0.028079s、peakRSS25336KiB；process_cpu_ns独立读数1080064201。测量至最终回执准备，尾部写入/stdio/provider终止另计。没有把helper计数当全部成本；输入构造、JSON、hash等完整进程费用在实际rusage中，未分离为纯求解器时间。

实际0模型、0真实用户、0原生Hepta运行、0生产采用；没有调用普通Agent/MCP、使用授权真实轨迹或获得真实在线收益。原科学仍只有这一次，验收没有第二次entry。

## 本次验收脚本自身的保留更正

第一次只读校验做了1487项，其中2项失败，因为reader把PRIMARY_INPUT中的完整datasets/cases JSON envelope与仅内部map/array比较。实际DIRECT.py 365/381/393保存和传递的正是完整原JSON，不是数据被改动。

已保留revision001完整reader/结果；revision002只把这两项改为完整JSON比较，并增加两份原文件SHA256字段核对。最终1489/1489一致。原46科学文件、31源成员和外部终态未改，主/参考模块0导入、0重跑。该更正属于验收reader，不是科学失败后的重试或修改候选。
