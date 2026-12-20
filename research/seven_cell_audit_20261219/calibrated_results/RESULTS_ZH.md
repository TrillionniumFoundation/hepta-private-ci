# 全新种子的校准与普通 replay 对照：完整结果解释

本次结果保留前一轮原始负结果，不修改旧确认分数。预运行发布提交为
`dedf995011fde4871229014bbd20d1890e40f1be`；正式种子为
2026122081–2026122088，每个种子三个相关条件，共24个case。
取样单元为8个seed，不能把24个case或96张确认panel当成独立重复。

## 结论

共同校准后，Coupled8整体NLL优于uniform，但新任务平均NLL与Brier仍未
通过uniform；它还在7/8个seed落后于校准后的Independent36，在8/8个seed
落后于普通replay logistic。此处的真实进展是发现并纠正原比较缺少绝对
基线、校准与普通强对照的问题。新任务学习质量和细胞架构优势仍然开放。

## 1. 源与数据顺序

输入协议先发布，104文件源副本随后固定。候选阶段保持原MEM/PRED拟合、
四组合选择和owner采纳行为，另存26维普通线性checkpoint。完成全部24个
raw fit和24个replay fit并由调用方固定CANDIDATE_SEAL，才开放校准标签。

五种模型每case共用128行Gaussian校准数据（两个task各64行），每模型
只拟合一个alpha∈[0,1]。校准数据的generator key使用old role、batch7，
semantic role明确为calibration、逻辑释放clock为9。第二次调用方固定
CALIBRATION_SEAL后，才生成task0/1×Gaussian/shifted-Laplace的确认面板，
每panel64行，总计6,144个确认标签；没有确认时回退、调参或换seed。

两次后续阶段都先恢复全部168个raw model pair及24个linear model，
确认阶段还先验证所有24个校准制品。alpha=0与HOLD完整保留。

## 2. 总体分数

| 方法 | raw NLL | calibrated NLL | calibrated Brier | calibrated accuracy |
|---|---:|---:|---:|---:|
| Frozen | 1.347014171 | 0.678436777 | 0.242903022 | 55.973% |
| Independent8 | 1.177705075 | 0.669393457 | 0.238922546 | 58.040% |
| Independent36 | 1.157476314 | 0.665722983 | 0.237135464 | 59.131% |
| Coupled8 | 1.088037233 | 0.669923422 | 0.238810947 | 57.861% |
| Replay logistic | 0.569332524 | 0.569302147 | 0.194336885 | 70.068% |
| Uniform（固定类别0平局） | 0.693147181 | 0.693147181 | 0.250000000 | 48.193% |

主比较calibrated Coupled8 − uniform为 **−0.023223758570**，8/8 seed改善。
24个case中22个改善、1个持平、1个变差；不能由seed均值改善宣称所有case均改善。
Coupled8有1/24个alpha=0，Frozen有2/24，其余三方法没有alpha=0。
Replay logistic有21/24个alpha=1，较好的分数主要来自普通模型本身。

同一新cohort中，raw Coupled8相对raw Independent36为−0.069439081006，
但共同校准后反转为 **+0.004200439006**：7/8 seed更差、1/8更好。
因此原raw NLL排序不能作为共同信用学习具有更强判别能力或结构优势的证据。
校准后Coupled8 − replay logistic为 **+0.100621275399**，8/8 seed更差。
这些都是有限样本的描述结果，没有新增显著性或普遍优势声明。

## 3. 新任务仍是关键未闭合项

| 方法 | calibrated旧任务NLL | calibrated新任务NLL |
|---|---:|---:|
| Frozen | 0.645819767 | 0.711053787 |
| Independent8 | 0.640972612 | 0.697814303 |
| Independent36 | 0.645177033 | 0.686268933 |
| Coupled8 | 0.643401707 | 0.696445137 |
| Replay logistic | 0.544629340 | 0.593974953 |
| Uniform | 0.693147181 | 0.693147181 |

Coupled8新任务平均 **NLL=0.696445137、Brier=0.251300594**，二者均略差于
uniform的0.693147181与0.25。新任务Gaussian分项NLL为0.704839826，
shifted-Laplace为0.688050447；新任务在3个seed改善、5个更差。
总体0.669923422的改善主要来自旧任务。
这项分解必须与总体均值一起报告，不能把总体主比较通过当作持续学习质量已闭合。

普通replay的新任务NLL为0.593974953，Brier为0.204615110；四个task/family
均值均优于uniform，全部24个case也优于uniform。但它的历史访问和训练预算
不同，因此不是等成本的架构因果比较。

## 4. 为什么这个普通对照不可省略

26维输入是公开context0/1各一个[1,flatten(6×2原始数值)]块，不使用teacher
权重或teacher提供的特征。原生成器的teacher logit对这段公开历史本来就是
线性的，故普通条件逻辑回归属于该有限生成族。这能检验复杂方法是否完成
本来可由小型模型完成的任务，不能据此推断所有真实时序任务都不需要GRU。

该对照从零训练，访问原64条warmup与24条新训练数据，pooled mean权重为64:24；
原方法也曾用warmup训练source，但当前增量更新不具有同样的历史replay。
原source warmup成本单列，不与单次candidate更新混为一个数字。
第一批干细胞模板和后续PRED实验应保留这一普通序列读出基线，再增加变长、
缺失、不规则时间和真正需要隐藏状态的任务，逐项检查新增机制的收益。

## 5. 推导及其范围

这是已有温度缩放思想的受限标量实现，并非新的RSI算法。固定margin下
F(alpha)=mean(log(1+exp(alpha*m))−y*alpha*m)为凸函数；alpha=0是uniform。
代码用归一化导数和最多64次二分，并实际比较0、1与最终区间端点。
被选候选在校准集的实测损失不高于同一计算规范的uniform，不推出未来测试风险。

普通logistic对全部26个参数（包括bias）使用lambda=0.1的L2，
B=mean(||phi||²)/4+lambda为梯度Lipschitz上界；固定1/B全批步长的精确
算术下降论证成立。14组独立解析数值夹具通过；新研究实现的10项测试通过，
含独立种子82581的三冷进程集成。完整数学推导在calibrated_fresh目录。

独立复核首次执行PASS：读取保存的输入、checkpoint与SQLite，独立复算所有
模型预测、原四组合选择、alpha记录与各分项指标，最大数值差7.11e−15；
另从零重演24×256次普通logistic更新，最终权重最大差1.11e−16，257个
目标轨迹值最大差3.33e−16。复核未重新拟合alpha、调参或生成新确认标签。
它验证了1,013个结果工件、51,742,268字节；完整说明见INDEPENDENT_REVIEW_ZH.md。

## 6. 实际计算与计时

| 阶段 | completed dense MAC | 全阶段wall秒 | 全阶段process CPU秒 |
|---|---:|---:|---:|
| Fit（含共享raw warmup） | 406,950,624 | 110.421306 | 64.538708 |
| Calibration | 16,318,592 | 7.460682 | 6.216210 |
| Confirmation | 31,223,808 | 14.156217 | 12.410342 |

合计 **454,493,024 completed dense MAC**。另有15,629,184 reserved MAC的
声明记录，已排除，不能再相加当实际执行量。每case replay完整fit_linear为
1,182,740 MAC，其中主256步为1,171,456，其余是末次目标/梯度与范数检查。
各stage跨度从协议/源/工件检查与模型恢复前开始，最终seal JSON写入前结束；
Python启动/import与最终写盘不在此跨度内，外部命令wall另存。
并发case/arm的CPU跨度重叠，不能求和，表中使用全阶段process clock。

新增数据为3,072个校准标签与6,144个确认标签；replay另访问1,536个原warmup
标签，256步共540,672次训练行访问。逐项标量计数、模型调用和工件字节另存；
这些是明示算法计量，不是硬件FLOP、实际能耗或全部Python/NumPy指令计数。

## 7. 交付与采纳边界

CANDIDATE pin：`97a059ee159afef551a06a5b971429ccc0aefae9b13117ebed12410732c0c532`。
CALIBRATION pin：`2339bae86f79728b005a6e55c945cdc08053fdf827f9875a5ee2a3b4016363e1`。
完整RESULT SHA：`fff06b166e973bebc594bddd6b428fe0a7851d324d7f8b6ce9c1e89a86b22bf6`。

输入protocol与运行PROTOCOL解析对象完全相同；因JSON序列化不同，字节SHA
分别为9306f695…与beb480d3…。两者分别记录，完整pin见SUMMARY.json。
每stage是新Python子进程独立启动；工具隔离环境中的pid数字可复用，本次
均出现pid=6，不能把数字不同当作冷启动证据。各自argv、UTC边界、退出码、
源验证与全模型恢复记录保留在calibrated_execution中。

calibrated预测是独立研究profile，不继承raw old-guard，也未取得新的owner
采纳记录；replay logistic不冒充已产品化的七谱系组件。原始完整预测、模型、
优化器、SQLite与各层封存保留在完整证据包；仓库提供完整源码与可读结果摘要。
