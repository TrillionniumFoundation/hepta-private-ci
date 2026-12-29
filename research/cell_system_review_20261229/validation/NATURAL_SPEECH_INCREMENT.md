# 自然语音增量复核：短波形状态路径接通，质量缺口仍开放

固定审计对象为 `fb4bb534f9fbb6f133a0f092e74ce516e75b2cb7`。本记录精读实际 data/model/train/qualify 源码、预运行协议、V1→V2修订、回执和两臂全部指标。独立核对47份公开文件的字节数、行数、SHA256与Git对象，以及运行绑定的14个科学输入；384条子集元数据的选样、有效长度、截断、speaker和digit统计也重新核算。见 [身份与算术结果](NATURAL_SPEECH_INCREMENT_IDENTITY.json)。root没有重新获取PCM、加载权重、执行forward或重训；上游科学运行和本次只读复核分别记账。

## 1. 实现与实际运行

FSDD固定源提交为 `26eb9aaf76e81b692f806f9140c2d2777410d7a1`。每speaker按冻结filename hash选64条，4个训练speaker、1个验证、1个测试，得到256/64/64条。每条取原始前4096个8kHz PCM16样本，最长0.512秒；padding不进入损失。三个split有效样本分别为888112、190330、180493。这是自定speaker隔离划分，不能套用官方标准split成绩。

HCSN按64×64 frame编码，读取两层最后有效frame的四个真实`b/ready`状态，拼成128维状态；128→64→4096 decoder只消费状态。长度用于输入mask、状态索引和指标mask，不进入decoder。MLP为4096→34→34→4096。HCSN末层未消费gate/out的2112参数被冻结，但其131072 dense MAC仍计入forward成本。

两臂seed2963、100次Adam更新、batch16、lr0.001、clip1，使用同一batch-index流；每臂1600次录音presentation、5532940个有效PCM target，padding数组位置6553600另计。只按0/50/100的validation选择checkpoint，两臂均选100。两次独立进程严格重载各通过11个功能门，reload/manual decode误差均0；实际输入、编码和状态梯度非零有限，target已detach；改变16499个无效padding位置不影响状态或输出。这是同一模型实现的跨进程功能资格，不是独立数值oracle或语音质量资格。

V1因cache字典按整数键迭代错误在首次初始验证失败，0次optimizer更新、0个checkpoint；已计算部分baseline并保存原始前缀，不能说完全没有计算。V2只修正cache访问，数据、预算、结构和目标不变；原source、stderr和失败回执保留。V2三个科学child均exit0，科学总9.849880秒、ROG外层10.083498秒，2核／2GiB，Python3.12.3、Torch2.9.1+cpu。

## 2. 质量与成本

|持出speaker输出|PCM MSE|global SNR / dB|
|---|---:|---:|
|静音|0.000155624833594|0|
|train-only平均波形|0.000182085153027|−0.681956354|
|HCSN正常状态|0.000222959502374|−1.561470863|
|HCSN循环交换状态|0.000222957361011|−1.561429152|
|HCSN全零状态|0.0575986366410|−25.683333037|
|MLP正常状态|0.000259508131014|−2.220720698|
|MLP循环交换状态|0.000259197165689|−2.215513482|
|MLP全零状态|0.00577404659909|−15.694013844|

root对16组完整指标重新按digit有效sample数加权，最大MSE汇总差5.42101e−20，SNR恒等式差0。HCSN比此次MLP误差低，两臂均输给静音和train-only均值。HCSN交换减正常MSE为−2.141362593429015e−9，MLP为−3.109653253145859e−7；交换后总体误差略降。非零梯度、输出改变或零状态性能下降不能单独证明状态携带有用内容；全零状态另有分布外干预的解释。

活动参数为HCSN282912、MLP283848；dense MAC为925696和279684，倍率3.30979248。单次训练／验证耗时2.732753457与0.145357654秒，倍率18.80020337。CPU实现、执行顺序和初始化影响保留，不能外推为通用推理倍率。

## 3. 七族与NDU开发结论

PERC已有真实文本、图像和短语音研究接线，统一多模态表示及有用语音能力仍开放。MEM/PRED应使用正常状态相对同分布错误状态的收益、强简单对照和独立未来数据检验信息价值；本轮test已经观察，不再充当新确认集。CTRL须把静音、均值、弃权等真实可行动作保留在效用／资源比较中，不能靠排除低成本动作使模型获胜。

下一项方法实验应分开内容表示、状态保持和decoder读出：冻结state只训readout、冻结readout只训写入／动力学、完整训练及强简单模型做同预算比较，在未观察录音上评价。时频／内容指标须预登记并使用独立评价器，不能事后挑选有利指标。音频MSE、图像MSE和文本NLL量纲不同，不能直接相加为NDU奖励；须先校准到真实行动后果、成本和目标，再使用 [预测分布到NDU条件界](../memory_utility_bridge/THEORY_V2_ZH.md)。

原始代码、协议、两臂完整指标、失败历史和私有产物保管身份见 [固定语音目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb4bb534f9fbb6f133a0f092e74ce516e75b2cb7/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction)。原始PCM和权重未由本次复核重新下载，不把元数据自洽替代独立重做。
