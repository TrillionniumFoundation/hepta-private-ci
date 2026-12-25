# 从实际源状态机收紧费用与尾部风险支持界

本项针对来源固定的 E6 六步控制任务。它不是对市场收益或真实 Laya 训练分布作假设，也不读取新的科学世界。源文件、版本与 AST 绑定在 SOURCE_FREEZE 中。

## READ、failure 与 REPAIR 不变量

`initial` 令 budget=3、broken=False、pending=None。只有 READ 减少一次 budget、创建一个 pending 请求；legal 要求 budget>0、未损坏且没有 pending。每个请求只在其 due boundary 完成一次，随后 pending 清空。只有该完成的 failure 分支把 broken 设为 True；REPAIR 必须在 broken 时合法，并将 broken 清为 False。

记迄今 READ、失败完成及 REPAIR 数为 r、f、k。从初态开始，逐转移保持

\[
0\le k\le f\le r\le3,\qquad f-k=\mathbf1_{broken},\qquad budget=3-r.
\]

failure 出现时不存在尚未修复的旧 failure，因为它对应的 READ 在未损坏状态开始，pending 阻止另一次 READ；REPAIR 则不能在没有 failure 时执行。因此修复次数最多3，而不是原先宽松的6。

所有 continuation 动作都使 tick 加1，tick最多6；终止动作不增加费用。令 p、c、d、l 分别为该域最大的 read price、repair price、duration 及 latency price。所有费用非负，故每一条合法路径都有

\[
fee\le3p+3c+6ld.
\]

该实数界可达到：选择全程最大费用及 duration、read delay=1，执行三轮 READ失败→REPAIR，恰好使用六步。合法控制不依赖隐藏物理状态、drive、reliability 或成功符号的具体值。

## 浮点误差与精确图费用

输入常数按其保存的 binary64 字解释为精确有理数。沿任一路径最多6个 latency product、6个特殊费用加法、6个 latency 加法；图边再有最多6个费用差分，总计最多24个相关浮点运算。两个域的最大精确费用分别约0.525与1.05。所有上述费用中间数绝对值小于2；binary64 round-to-nearest 的单次绝对舍入误差至多2^-52。保守累计24×2^-52小于预先使用的2^-40留量。

这个论证先以最大精确前缀费用加18次舍入余量归纳得到 charge 中间数<2，再对 after-minus-before 的局部费用误差及最多六条图边求和。既有误差不是在每条边重复按整个路径长度累加。程序以实际源 successor 的 charge 字作为抽象状态键，保留不同加法顺序，并核对全部保留路径的实际 charge 与精确费用。

因此取 U=1+3p+3c+6ld+2^-40，loss=-reward+fee 的完整支持为[-1,U]。对固定候选阈值 eta_c 和父网格点 eta，risk coordinate 的范围宽度可收紧为

\[
B_\eta=20\{(U-\eta)_+ +(U-\eta_c)_+\}.
\]

其下端为 eta-eta_c-20(U-eta_c)_+，上端为 eta-eta_c+20(U-eta)_+。当两个阈值都不小于 U，坐标为确定性常数，宽度与方差为0。paired mean 改善的支持宽度为2(U+1)；calls 的原宽度12保持。pooled 可使用两域 U 的最大值，域内使用各自的 U。原[-1,3]网格和 h 离散化界依然有效；完全不依赖 pilot 实测最小值、最大值或未来结果。

## 有限抽象控制资格与总体枚举成本

验证器原样执行来源固定的 validate_public、initial、legal、due_request、successor。对每个域的64条 delay 序列，遍历所有合法 WAIT/READ/REPAIR 及两种成功符号和 failure。合并键保留 tick、budget、pending、broken、三种计数、charge 和 elapsed 的实际浮点字；history 的具体符号对这五个函数的合法性和费用增量没有影响。它只合并控制等价状态，没有合并或计算神经网络状态。

六个 RNG 调用不是六个小世界：前五个调用各抽取六个类别，第六个抽 prior distance。声明的独立类别笛卡尔积分别为 IID 的3×48^6=36,691,771,392，以及 OOD 的3×72^6=417,942,208,512。这里只计算类别产品，不声称证明128位 PCG 种子到产品空间的满射或严格均匀性；完整模型总体不能因调用次数只有六次就直接当成几十例枚举。

此次有界控制资格无随机抽样、Actor、条件 PMF、训练或权重修改。有限验证补充源代码归纳；它不是新的端到端质量实验或已达成总体统计结论。
