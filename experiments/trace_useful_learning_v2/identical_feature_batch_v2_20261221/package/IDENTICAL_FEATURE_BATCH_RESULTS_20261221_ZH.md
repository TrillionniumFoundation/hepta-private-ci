# 相同特征批次 V2：唯一精确资格与实际成本

## 结论与范围

唯一事件 `online-identical-feature-batch-exact-qualification-d01ae8c518bc-v2` 已真实完成。ROG durable job `1a29ee23956-d253-bee8` 的权威终态为 succeeded / exit 0，无取消、超时或自动重试。112个固定阶段全部符合预期：104个正常阶段、8个预定拒绝。11747项检查通过，43370个精确标量比较，21次完整状态对照。没有新目标、原生forward或模型调用。

对原四个Cell各自固定的八行，严格相同的是完整23维feature的原binary64字节，目标仍各不相同。新路径将这八个相同方向合并为一次精确更新，同时保留全部原成员、目标平方和以及不可约组内误差。四个主问题每次4087次算术attempts，旧8行Woodbury每次33164次；此次对应CPU为61.950–63.550毫秒与421.966–425.961毫秒。原16个面参数的f64原字节不变，预定选面仍3/3/2/3。此结果解决这个固定相同方向批次的重复工作；没有证明任意低秩批次、完整训练或BP比较的普遍优势。

完整科学输出为115个regular files（含自身manifest），11924773字节，最大单文件1276855字节。原16MiB总/4MiB单文件硬限额未触发。实际容量资格只属于此次固定输入；原16384-bit通用Fraction上限仍不能静态保证所有输入装得下。

## 为什么不能只保留均值

设共同feature为x，各原行权重ω_i≥0、目标y_i，W=Σω_i、m=Σω_i y_i、q=Σω_i y_i²。对W>0：

$$
\sum_i\omega_i(x^T\theta-y_i)^2
=W(x^T\theta-m/W)^2+q-m^2/W.
$$

因此均值能描述参数相关部分，却不能取代最后的常数和原成员。本实现直接保存原行并累计W/m/q，没有构造浮点均值伪Observation。数值公式对原固定Frame/anchor/prior工作，保持先验只加一次；完整推导见 `execution-bundle-v1/plan/THEORY_IDENTICAL_FEATURE_BATCH_20261221_ZH.md`。

原四Cell的实际保存scatter均严格正；weighted控制也严格正，W=83/12；lambda=1控制仍保留相同原目标scatter。全零权控制W=m=q=0，数值不变但八个成员仍加入。在本报告所引AGGREGATE中，y已按原Frame的2^dy缩放；其scatter是该坐标的精确值，不能直接当物理SSE。

## 实际覆盖与独立读回

每Cell从同一keep/base比较V1八次single、V1 Woodbury和V2共同特征更新，分别与完整重建逐字段相等。字段覆盖data/total moments、P/v/R/S/t/C、Problem/Frame和全部成员；原参考矩与16面有理向量/损失/KKT、f64系数也逐项检查。

Cell4另覆盖分数权重（含一个零权重）、固定lambda=1、全部零权重。weighted结果逐个删除原八个key回到base，证明没有用平均伪成员替换原来源；prior控制对五条路径核total−data等于同一先验；zero控制保留完整成员而数值不变。两套控制的完整FitResult与reference一致。

八个预定拒绝为list、33成员、空tuple、错类型、重复key、已有key、错误feature和算术预算1。错误feature来自原row1，事前固定，未换样本。预算拒绝记录2次attempt，其中1次尚未执行算术；总V2 24603 attempts必须减去这一次才能描述已完成算术。其余拒绝不进行算术更新。任何假检查都会由原Trial.check抛出，最终整体状态不能PASS。

只读回验job `1a29ee6aa3d-d253-bf2c` 再次exit0，518项检查通过：93个冻结源/输入、114个manifest所列输出、完整115文件目录、14份exactbin结构和全部数值fingerprint、7对reference/V2完整字节、7份2560成员、32份原面系数与16份控制面系数、完整control FIT等。该步骤没有导入求解器或模型；CPU5上0.055660099 CPU秒、0.058522585 wall秒，与原CPU0科学计时分开。

## 分阶段成本：此次已保存记录

以下为同一次事件内四个不同Cell的CPU毫秒；完整原始CPU/wall和所有计数在 `execution-bundle-v1/execution-v1/STAGES.json`，只读聚合在 `SAVED_STAGE_COST_ANALYSIS_V2.json`。

| 固定问题 | 从moments完整分解 | 原8行Woodbury | 八次single合计 | 同feature V2 | Woodbury/V2 CPU比 |
|---|---:|---:|---:|---:|---:|
| cell4 | 215.955 | 422.998 | 495.776 | 63.021 | 6.712 |
| cell5 | 215.429 | 425.961 | 499.900 | 62.891 | 6.773 |
| cell6 | 216.639 | 425.758 | 499.870 | 63.550 | 6.700 |
| cell7 | 215.622 | 421.966 | 501.390 | 61.950 | 6.811 |
| 四Cell均值 | 215.911 | 424.171 | 499.234 | 62.853 | — |

四种路径的主问题算术attempts分别为27574、33164、34576、4087。V2相对Woodbury减少87.6764% attempts；相对完整分解减少85.1781%。实际CPU比6.700–6.811（对Woodbury）、3.409–3.481（对完整分解），只能描述这些四个固定实例。四Cell不是四次同例重复试验，主机也非独占，不能据此宣称稳定生产速度比。

完整分解一列从已构建moments开始，包含21维P与v/R求解的24 RHS，不含原row Gram构造；三个更新路径均以已有base为前提。不能把这张表写成全训练端到端成本，也不能把初始化费用从系统总成本里抹去。

weighted控制的V2为62.001ms/4087 attempts，原Woodbury为358.998ms/29712 attempts；其正权方向实际7个。lambda=1控制为62.449ms/4087，对应原Woodbury425.130ms/33164。全零权V2为79 attempts，记录wall0.315642ms；该短stage的CPU字段为0，不解释成免费运算，也不计算除以0的速度比。原全零权batch记录10522 attempts。

重新选四面是额外工作：12个四面stage全部保留，单stage的实际CPU为137.001–156.972ms、attempts为24553–27889。上表的更新stage未包含这些面求解和精确oracle比较。新算法减少了相同特征批次更新成本，没有删除约束面的资格工作。

## 全事件成本与预算

launcher记录20.497235986 CPU秒、20.822771400 wall秒，用户20.398293秒、系统0.098963秒，最大RSS42520KiB。112阶段CPU和为19.288436485秒；其余包含输入/输出、完整比较、身份核验与其他控制开销。16,162,170 kernel attempts包含11次raw shard构建、12920原row moments、11完整reduction、17 LDL（维数和278）、408 RHS、47正rank更新、7 downdate、12四面选择。参考比较自身算术也在COUNTS单列，不能隐藏。

V2共有15个start、7个commit、6个正权rank update与1个零权numeric noop；64个成员检查、56个原成员保留、7次共同feature缩放、56次目标缩放。总24603 attempts含一项预算拒绝的未执行attempt；没有改变冻结预计数来取得PASS。

实际标准库metadata准备为0.272584305 CPU/0.276793161 wall秒，0数学模块导入。输出容量元数据的早期schema解析失败原件保留，之后仅修十进制字符串解析，未运行求解。字节复制、归档和传输另记其durable jobs，不纳入上述算法stageCPU。

实际资源为ROG新独立目录，Python3.14.4、85外部pins、固定CPU0/1CPU quota/512MiB内存与AS、45CPU/60wall（H外层75秒）。先核另一f64事件权威终态才启动；原V1与任何退役target均未改动。运行前后93个冻结成员相同，runtime前后核验通过。整体源码/运行时冻结SHA：

`45ed7382eaa112d4376ccc6d1a227e7fa8c67a6499b32da06c437bd806f0acd2`。

## 可交付与仍未证明的边界

此接口仍是研究数值状态：要求同一固定Problem/Frame、原feature字节严格相同、有界物化成员和真实原权重。它不做任意低秩近似，不接受近似相同feature，不生成授权，不代替生产Ledger/撤回/installed-owner合同。不同feature必须明确使用别的已资格路径，不能静默套用本公式。

原在线事件中8行Woodbury较慢的事实和原全部源码/输出保持；本次另立V2实现及一次独立资格，改善只针对已证明共同方向的批次。没有新forward、CE或BP结论。由于主16面f64字节与原候选完全相同，也没有为这次纯数学重用重复96次native前向。

结果包保留全部原状态、成员和面、所有冻结计划/输入、真实权威终态及518项独立读回。发布应展开这些文件并复用相同Git对象；运输归档身份另存，不把相同大归档和全部展开内容重复嵌入Git。
