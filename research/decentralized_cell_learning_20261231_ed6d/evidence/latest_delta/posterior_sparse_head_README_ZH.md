# 两个固定posterior字段的稀疏读出：实际保存数据结果

原字段保持不变。将中心化二分类行和反对称posterior系数展开后，HCSN只需6个非零分数项，EWMA只需7项。两者选用同一bank的索引0、2、7；完整字段和模型来源都保留。

固定代码与证明提交：[7ced0ba24e8855f778283c75d26bfe5016b8198b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ced0ba24e8855f778283c75d26bfe5016b8198b/tools/hcsn/posterior_sparse_head_20261230_r5)。

## 实际检查

仅消费既有TRAIN的384条已保存特征与q；源与协议先冻结，单次本地标准库算术执行0.825552183秒，30秒外层硬上限。执行身份为1f739e3f-d52b-4c4a-9f3d-a8586cc8e426。新数据、LP、核心与过滤调用均为0，没有改变新数据验证。

| 指标 | HCSN | EWMA |
|---|---:|---:|
| 非零分数系数 | 6 | 7 |
| 纯F32系数载荷 | 24字节 | 28字节 |
| 原始两类字段载荷 | 384字节 | 384字节 |
| 现成h/q上的乘法 / 加减 | 6 / 8 | 7 / 9 |
| 实际最大浮点偏差向上界 | 3.969444e-17 | 6.331331e-17 |
| 传播舍入误差向上界 | 5.785671e-17 | 7.432433e-17 |
| 原354约束最小边际余量向下界 | 9.992490416e-6 | 1.000224129e-5 |
| 384条决策保持 | 全部 | 全部 |
| 原固定度量改变量上界 | 0.4612720852 | 0.4686409411 |

完整精度保存于RESULTS.json与SPARSE_HEADS.json。每条实际稀疏浮点结果均用精确Fraction传播误差；同时核对原稠密读出误差界不跨零。因此该保存面板上可确认决策保持，而非只比较显示小数。

## 可复现入口

将原POSTERIOR_REACHABILITY_V1.zip和R2 TASK_EDIT_RESULTS.zip提供给同目录的qualify_saved.py：

    python qualify_saved.py --posterior-archive POSTERIOR_REACHABILITY_V1.zip --train-archive TASK_EDIT_RESULTS.zip --output-directory NEW_DIRECTORY

输入身份与源身份在结果中。脚本不用NumPy、SciPy、金融图或训练器。外层预算可用timeout 30s施加；输出目录必须新建。

## 使用边界

这是同一参数字段的代数编译。原始RMS代价没有下降，训练任务也没有重新拟合。读取压缩不删除12假设过滤器；当前代码消费已生成的24维h与24维q。索引、代码、元数据、概率状态与误差检查成本另计。纯系数载荷下降不等于文件体积、完整内存或全网延迟按同一比例下降。未进行速度基准或HIA原生执行。

THEORY_ZH.md还给出完整对称约束下的投影引理、保持原度量的条件、近似镜像误差项，以及“只保存差分posterior”不能一般闭合状态的反例。原48维新数据验证仍使用冻结93a45fc版本。
