# 保存结果诊断 v2 revision_02：消除重复 Fraction 构造，原上限不变

## 原失败保持

诊断 v1 的 H 1a2a68b9cc5-d253-18906 实际退出 1；根已核完整持久、终态确认、双 EOF，stdout 1640 B、stderr 0 B。作者完整只读 RESULT.json 与 MANIFEST.json：1948 B / 834e7545a11645b6126537f8ca5bbf1fe3d32518742f8ce3fa4578fcb035bd5b，1236 B / 010fca0f4cfe37bf1f197af0f8702818b5df99dd129d0b1374b11e07e8de527d。

首错 saved_algebra_operation_cap；attempts=returned=100000000，blocked=1，maximum_observed_bits=3969。进度2635/3072行、26350/30720前缀、82/96完成volume、5/6完成trial。记录中的77.418682669秒wall、76.571771941秒CPU属于失败RESULT保存前快照；完整进程费用仍由实际H定义。原126件输入的末尾完整重读没有完成，部分输出不作完整诊断结论。

PRIOR_DIAGNOSTIC_FAILURE.json 保存两个原件完整文本/身份和根已观察的H事实；原目录及MANIFEST列出的全部负项/部分行/五trial保持不动。新请求用独立v2源码/输出/key，旧请求不重放、不改为成功。

## 三项等值复用

1. row()已对每角色、每指标计算完整320叶精确期望。decomposition()又计算相同before/after。本版直接传入同一份不可变Fraction均值；两角色全部叶、得分、计数和语义检查仍执行。
2. 每行的dn_i=n1_i−n0_i与指标无关。原先四个指标各构造320个Fraction；现在每行构造一次，四次分解均核长度/类型和逐项整数差相等。
3. LEAF_MACS是固定320项向量。原先每行每角色重新构造320个Fraction；现在全流程由同一个Arithmetic实例构造一次不可变tuple。各角色仍逐字核保存leaf_macs/leaf_image_index/leaf_route，row()另核tuple与固定向量相同。

没有跳过零值、零权、负行、输入或指标，没有改变Fraction计数口径。Arithmetic._reserve/_finish、16384位上限和100000000次上限的全部源码逐字不变；每个实际新增Fraction返回仍先预留并计账。复用引用不创建新的Fraction。输入解码、哈希、压缩及整数/比较操作照常计入真实CPU/wall/IO，Fraction数不等于总计算成本。

## 精确恒等式

令D=2^208，E(n,x)=Σ n_i x_i / D，dx=x1−x0，dn=n1−n0。原完整角色均值B=E(n0,x0)、A=E(n1,x1)不变。逐指标仍精确计算并核：

A−B = E(n0,dx) + (dn·x0)/D + (dn·dx)/D。

本版只复用A/B/dn，三项分解仍分别精确计算，恒等式没有改成近似或容差。I/IT像素取消、TI四计数、actor2归一概率/纯投影界、全律MAC差、负行列表和保存五门核对全部保留。原参考梯度/均值解析与reference→row分解不改。

## 完整流程计数及采用的保守界

单位为一次通过现有Arithmetic方法生成并检查的Fraction结果。固定源码完整成功路径逐调用展开如下；右栏是本修订采用的逐函数上界。取整余量明确列出，不依赖实际数据零值。

| 区块 | 逐调用展开 | 采用上界 | 依据 |
|---|---:|---:|---|
| dot(n) | 2n+1 | 同左 | n乘+n加+零初值 |
| expectation(320) | 963 | 同左 | 320整数+320乘+320加+零+DEN+除 |
| 新decomposition每指标 | 2574 | 同左 | dx320+963+643+643+差1+三项求和4 |
| 新row每行 | 22867 | 23000 | 两角色2×6125+dn320+4×2574+MAC差1 |
| prefixes每行 | 1058 | 1100 | 初值5+10×104+末尾像素恒等式加法1+fee1+残差6+返回差1+返回界4 |
| Reference.prediction每行 | 590 | 600 | moments3+gradients192+三个dot387+CE标量8 |
| Reference.baseline_bridge每行 | 3864 | 3900 | 概率320+求和321+moments3+2×1610 |
| Trial.add每行 | ≤35 | 40 | 15均值/3预测/至多4分组/1投影界/2路由/8桥/2残差 |
| 每seed Reference初始化 | 201744 | 202000 | 64+195+512×390+201+576+384+128+516 |
| 每trial step | 786 | 800 | 原64字及四内积核对 |
| 每trial初始化 | 53 | 60 | 原均值/分组/桥的零初值 |
| 每trial finish | 174 | 200 | 原完整均值/负行/五门及比例核对 |
| 全局MAC常量 | 320 | 320 | 只构造一次且完整计账 |

旧row为32171（2×6445+4×4820+MAC差1）；旧decomposition为4820，含重复dn320与2×963均值。旧完整展开上界为：

3×201744 + 6×(786+53+174) + 3072×(32171+1058+590+3864+35) = 116481006。

新完整展开上界为：

320 + 3×201744 + 6×(786+53+174) + 3072×(22867+1058+590+3864+35) = 87899438。

实际采用保守界为：

320 + 3×202000 + 6×(800+60+200) + 3072×(23000+1100+600+3900+40) = 88594760。

右栏逐项覆盖左栏，再明确留695322次取整余量；低于原100000000次cap，剩11405240次。没有把这一取整界说成实际返回次数。均值/dn/MAC三项重复构造分别减少23666688 / 2949120 / 1965760，总28581568；计算口径未改。

ALLOCATION_BOUND.json同时列出展开值与保守值；runner的ALLOCATION_PLAN只把右栏作为完整成功上界。最终要求attempts=returned≤88594760且blocked=0，原cap仍100000000。所有位宽/IO/时间/证据门依旧可能拒绝；上界证明不等于新诊断实际通过。

## revision_02 静态修订边界

candidate_v1 的SOURCE_FREEZE 1433f762c2fed333b7aff014dc804ede3627d7c60c4f63b65c848a9b7e1c3376保持不动。独立逐调用静审发现其prefixes表漏了末尾exact_pixel_route_identity中的一次a.add；根确认该候选未发表、未派发诊断。本修订补计该次操作并采用逐函数保守界，不能以实际零值减少的分组加法抵消遗漏。

数学代理完整静读相关五函数及runner链，确认上述展开计数、三项复用等价性和原Arithmetic/reference/reducer字节；范围不扩为IO/owner全闭包或实际执行通过。本修订仅更改runner静态计划常量与文档/请求绑定，math/rows的复用实现同candidate_v1原字节。

## 原范围和请求保持

固定三seed、六旧失败、96端点volume+3参考NPZ、3093个选中NPY、3072行、30720前缀及原126件首尾身份不变。六次trial.finish仍核全部平均值/负行/五门/拒绝；rt.final_inputs及source/runtime末尾全字节复核保留。

900秒外层、870秒工作、895秒收尾、512MiB、CPU100、输入384次/512MiB、全部原输出/记录/fsync界限不变。本修订SOURCE ONLY，没有运行资格、诊断代数、模型、梯度、LP、端点、云或Git。

新源码为 /home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnosis-source-282018167c22-v2/revision_02。
未创建的新输出仍为 /home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnosis-result-282018167c22-v2；根已确认旧候选没有派发，无未知job被改key规避。
根独占发表、完整normal-ref核验和唯一新请求；SOURCE_FREEZE或请求模板不等于实际成功。
