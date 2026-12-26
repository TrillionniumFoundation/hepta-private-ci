# 已知八个答案 token 的直接输出头构造

本实验使用固定 Pythia-14M checkpoint 的原始 untied 50304×128 输出头，在隔离加载的模型中实际写入 F32 head。目标是一个64-token prompt后的8个已知真实续写token。它接续既有 matched_readout_training 和单对可识别性研究，不宣称首次 SVD 权重编辑。

## 代数合同

H的列是目标序列teacher-forcing下的8个hidden向量，P的列是32个保护前缀的hidden。令Π=I−PP⁺，U=ΠH。U满列秩时，选定目标logit补丁D后，ΔW=DU⁺满足ΔWH=D、ΔWP=0。每行的最小范数线性方程解给出唯一最小Frobenius等式补丁。其他可行补丁与此解之差在U的零作用方向上，与最小解正交。

每个目标位置以原始完整词表logits a和目标y构造margin κ=1。解标量方程t−a_y=Σ_{j≠y}(a_j+κ−t)_+，并设v_y=t−a_y、v_j=−(a_j+κ−t)_+。排序阈值给出此单位置最小欧氏logit改动。将这些v作为D各列。D逐列最小不代表组合后ΔW是全部margin不等式下的联合最小范数解。

固定backbone且只有head改变时，在精确算术下可归纳：若此前生成token与已知答案相同，则当前hidden等于对应teacher-forced hidden；正margin保证下一greedy token也是目标。故全部边界成立时完整8步greedy rollout跟随已知答案。随机采样的概率仍由完整softmax决定，报告已知序列的条件log概率。

满列秩是本构造对任意D的充分条件。秩不足时选定等式D的可行条件为D(I−U⁺U)=0；当前实现会记录数值rank/condition拒绝，不把一个数值拒绝当成所有margin任务不可行的证明。指定保护占满hidden空间时，非零严格等式补丁不再有自由方向。

## 实际验证与数据

固定原48个训练文章的最后16个作为保护，每篇位置63/127，共32个前缀。目标文章从新固定排列中选取，排除原48个训练文章；不按loss/成功率替换。head文件和PATCH_COMMIT先保存，随后才读取测试split。新16个评估文章排除前一共享场研究的32个测试文章。所有抽样规则已写入PROTOCOL。

F64构造检查等式残差、保护残差、投影条件数和逐列KKT量。随后实际写入F32权重，完整模型逐步生成8token；32保护前缀检查完整词表logits与argmax，并加一个完整model forward探针。16篇评估文章记录平均ΔNLL、最差四篇平均ΔNLL、KL和全部文章结果。成功写入指定答案不自动意味着未见文章质量改善。

forward hooks与调用者计数互相核对；完整state_dict除head外的SHA必须保持，原公开checkpoint文件不修改。保存真实编辑后的F32 head、F64低秩因子、全部相关hidden/labels、输入token、固定源码和结果。没有gradient optimizer，没有事后挑选另一个目标。运行失败及质量失败都保留。

完整成本包含已有环境复用/新增依赖、模型与数据校验/复制、观测、矩阵分解、实际权重写入、greedy生成及独立全词表复核。该实验不与不同目标/不同硬件上的BP耗时作速度倍率比较。

## 冻结前独立静态审查落实

修复计数字典被同名循环变量覆盖的问题。构造前保存 PREPATCH_INPUTS.npz，使数值 rank/condition/equality guard 失败仍有原始输入可复核。固定抽样后对文章 SHA 和64-token prefix 做去重断言，失败直接记录且不重抽；测试集仍只在补丁承诺后读取。独立部分具体是 NumPy F64 分数重建，指标函数与主流程共享；额外128次逐行 head matvec及构造中的8-row parent scoring分别记账。完整文件与体积门同时满足后交付状态才成功。
