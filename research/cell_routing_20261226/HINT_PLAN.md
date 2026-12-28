# 类别不平衡、需要拒绝的三个新菜单

先固定输入和方案，再训练并查看预测。之前的[示范重抽样](RESAMPLE_RESULTS.md)只在一个条件下通过。本次使用此前没有用来选择读出的三个业务域，测试每个域单独收集的全部示范。没有采用或重放其他模型的回答。

## 数据与许可

Gaurav Arora、Chirag Jain、Manas Chaturvedi、Krupal Modi，2020，[HINT3: Raising the bar for Intent Detection in the Wild](https://aclanthology.org/2020.insights-1.16/)。使用 [Haptik 原仓版本](https://github.com/hellohaptik/HINT3/tree/99965c892ea9a6801a87083d3861b0b04c91a4e7/dataset/v2) 的六个 CSV，[许可声明](https://github.com/hellohaptik/HINT3/blob/99965c892ea9a6801a87083d3861b0b04c91a4e7/LICENSE.md) 列明 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 与 [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/)。这是 v2 更新数据，不能与论文 v1 数字直接比较。只发布程序、汇总与摘要。只读前两列，类别按原字符串排序，名称转为小写并将下划线替换为空格。固定与此前相同的多语 E5 小型编码器。聚合前先按训练集向量均值中心化并逐行单位化。整个评测集从不参与这个均值。

|菜单|训练|类别|测试|无对应动作|去重测试|去重无动作|
|---|---:|---:|---:|---:|---:|---:|
|Curekart|599|28|991|532|918|473|
|Powerplay11|471|57|983|674|979|672|
|SOFMattress|328|21|397|144|391|140|

测试中 NO_NODES_DETECTED 标成无动作。除全量外按 NFKC、大小写折叠、空白规整，剔除同域训练及同域测试内重复文本的全部测试副本。保留原训练分布。语料用于离线模拟动作选择，不表明用户授权或消费。

## 读出与推导

每类 $c$ 有 $n_c$ 条单位示范、向量和 $s_c$、名称方向 $p_c$。在至少两条示范的类别中等权平均 $(\lVert s_c\rVert^2-n_c)/(n_c(n_c-1))$，截断到 $[0,1]$ 得 $r$。在所有类别上平均 $p_c^Ts_c/n_c$ 并截断到 $[0,1]$ 得 $a$。在固定坐标和类内独立同分布的近似下，前者估计均值向量 $\mu_c$ 的平均平方模。用 $a p_c$ 预测 $\mu_c$ 的平均平方误差约为 $r-a^2$。若示范噪声和先验偏差不相关，给名称预测增加 $b$ 个伪样本，平均误差模型为

$$[(1-r)n_c+(r-a^2)b^2]/(n_c+b)^2.$$

对 $b$ 求导可得最小点 $(1-r)/(r-a^2)$。实际采用 $\beta=a(1-r)/\max(1/d,r-a^2)$，读出右侧为 $s_c+\beta p_c$。归一化后略去正的分母。坐标中心、名称可靠性和噪声从同一批估计，样本非独立、每类分散程度不同及单条类别都会使模型失配，推导不保证准确率。

令 $G$ 为[类内散布](POOLED_PLAN.md)，$m=N-K$，$d=384$，$t=\operatorname{tr}G$，$z=\lVert G\rVert_F^2$。借用 Chen、Wiesel、Eldar、Hero 的 [OAS 收缩估计](https://arxiv.org/abs/0907.4698) 计算

$$\rho=\min\{1,[(1-2/d)z+t^2]/[(m+1-2/d)(z-t^2/d)]\}.$$

分母不正取 1，迹不大于 $10^{-12}$ 时直接用单位阵。否则用 $(1-\rho)G+\rho(t/d)I$ 求解并逐类单位化。高斯同协方差假设不一定成立。保留旧读出、只换名称系数和只换收缩三个对照。另报固定线性、纯名称与 [Adam](RESAMPLE_PLAN.md)，各自从同一组训练输入开始。

## 共用拒绝判据

对每个训练点在原始单位向量上求最近邻余弦。第一次排除规范化文本相同的组，第二次还排除同意图的全部示范，后者作未知意图的代理。以两列相似度中出现过的值为阈值候选，要求第一列至少八成可通过。最大化第一列通过数加第二列拒绝数，平局先多拒绝代理未知，再取大阈值。测试只需与全部训练点的最大余弦不小于阈值。所有算法共用门控，无法从代理分布推断对真实未知意图的保证。

## 成功条件

每域按全量与去重结果取交集。只在已接受且有对应动作的题上，对主方案与 Adam 的净正确数按真实意图求符号检验。要求总净增益为正、非平组单侧符号尾不大于 1/60，且正确数不低于旧读出、固定线性、名称先验。三域都在本次比较族内，独立符号仅是假设。平衡正确率为可用动作题选对比例与无动作题拒绝比例的均值，必须严格超过 1/2。关闭门控后在所有可用动作题上正确数也不能低于 Adam。三域全通过才报告一致收益。新域结论不覆盖旧九臂 216 个条件。

单独记录拟合、拟合加全量预测的 20 对单线程时间，预热两轮后轮换先后，逐次验证预测。共享门控只测一次，向量准备、编码和网络不计入。只有该域质量过线且两项中位数同时下降才报告满足本次加速条件。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
python3 -B hint_source.py "$v2" "$encoder" input
pin=d6545ac3a114d36bc34b82bf6dc98989fd2ba23b63d79106234a4381c9d809bb
python3 -B -m unittest test_hint_readout test_hint_trial
python3 -B hint_trial.py input "$pin" test >local-hint.json
python3 -B hint_trial.py input "$pin" measure >local-measure.json
~~~
