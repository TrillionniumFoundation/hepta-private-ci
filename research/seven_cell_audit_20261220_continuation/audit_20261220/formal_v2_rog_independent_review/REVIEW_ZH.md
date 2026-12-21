# Formal V2：ROG 固定协议复现的独立读回审阅

日期：2026-12-20（America/New_York）。审阅者：neuroscience_research。结论：**PASS，范围为固定协议复现、数值读回与归档完整性。**

ROG 执行发生在原结果已被查看之后，沿用原源码、协议和 seed。它是确定性复现，**不是新增独立确认，也不是原工件的逐字节恢复**。审阅没有调用项目训练器、数据生成器、校准拟合器或 native 函数，没有运行组件删除诊断。

## 1. 固定对象

只读 study：/home/qian-qi/hepta-seven-cell-4f93-ordinary26/regularization_v2_reproduction。
审阅目录：/home/qian-qi/hepta-seven-cell-4f93-ordinary26/formal_v2_independent_review_v1。

| 身份 | 新复现 SHA-256 |
|---|---|
| CALIBRATION_SEAL.json | 840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3 |
| FIT_SEAL.json | 11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0 |
| PROTOCOL.json | fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34 |
| RESULT.json | 28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546 |
| SOURCE_MANIFEST.json | 5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331 |
| REPORT.json.gz | 5b4da8f3eaf7823bd2c02cc52f7b5532f3bc3ecd86ff228d4981f9eda951cd98 |

141 个冻结源文件的字节数及 SHA-256 全部匹配原清单，协议 pin 也与原运行一致。study 的全部 1,165 个文件在审阅前后重新取摘要，集合与摘要均未改变。审阅输出在独立目录，不进入 study 或完整 ZIP。
四个 fit 分区互不重叠并覆盖 case 0–23。8 份外层执行收据 exit_code 均为 0，日志摘要匹配。四个 fit 阶段及 fit seal、calibration seal、confirmation 的成功收据、source/protocol、postchecks、prepared/final 内容和上游 pin 均已核对。

## 2. 设计与统计单位

- 七臂是 zero_jacobi、zero_sequential、reg_jacobi、reg_sequential、ordinary26、zero_frozen、reg_frozen；另含 uniform 评分与 ordinary_source 旧任务诊断。
- 8 个 seed（2026122201–2026122208）× 3 个相关参数（−0.6、0、0.6）形成 24 case。确认评分的完整 seed × rho × task × family × arm × profile 集合有 1,536 个唯一键。
- 每个 seed 先平均 3 rho × 2 family 的 6 个面板，再作 seed 内配对对比，最后平均 8 个 seed。统计单位是 8 个 seed；不把 24 case、96 面板或 6,144 行当成独立重复。
- 主指标仍是新任务 calibrated NLL 正则化主效应。源码、超参、步数、候选、评价指标未因复现结果重选。
- L2 改变 warmup 和 replay；顺序只改变 replay。旧/新 replay 任务质量各 0.5，并非每行等权。主指标包含每臂自己的校准，衡量固定整条管线。

## 3. 独立读回方法

脚本重新实现 NumPy 前向和评分，没有导入冻结研究实现。从保存 checkpoint 检查 MEM、GRU、ordinary26 的训练终态损失、L2 目标、校准及确认 margins，并核对封存 alpha 的应用。
168 个 alpha 核对范围、573 个候选损失、7,540 条导数轨迹和凸目标 KKT；没有新拟合。全部 1,536 键的 NLL、Brier、error、accuracy、48 条 ordinary_source 诊断、seed 均值及 156 组因子/基线对比均重算。

| 检查 | 最大绝对差 |
|---|---:|
| 独立 checkpoint 前向 | 3.552713678800501e-15 |
| 独立 panel 评分 | 8.881784197001252e-16 |
| seed 配对对比 | 1.1102230246251565e-15 |
| 重算主效应 vs 原保留逐 seed 数值 | 1.1102230246251565e-16 |

新保存 RESULT 内 8 个主效应与旧摘要保留值逐值相同。独立重算的至多 1.11e−16 差异与直接读值比较应区分；这不支持判断新旧完整数组的逐位关系。

## 4. 主要结果

| 臂 | 新任务 raw NLL | 新任务 calibrated NLL | 新任务 calibrated accuracy | 旧任务 calibrated NLL |
|---|---:|---:|---:|---:|
| zero_jacobi | 2.523811282090 | 0.695028790480 | 0.527343750 | 0.671566182623 |
| zero_sequential | 2.533251109358 | 0.695010807781 | 0.529622396 | 0.671973040106 |
| reg_jacobi | 0.661129940617 | 0.646859826789 | 0.603190104 | 0.625133657745 |
| reg_sequential | 0.661133200506 | 0.646863619745 | 0.603190104 | 0.625133581393 |
| ordinary26 | 0.604274891155 | 0.599520505951 | 0.657552083 | 0.570824641820 |
| zero_frozen | 1.658009192443 | 0.709770033759 | 0.499023438 | 0.663627523910 |
| reg_frozen | 0.716868740943 | 0.689024885843 | 0.521484375 | 0.628079034616 |
| uniform | 0.693147180560 | 0.693147180560 | 0.505208333 | 0.693147180560 |

正则化主效应为 **-0.04815807586338146**，8/8 seed 为负。Order 主效应为 -0.000007094871552038029，interaction 为 0.00002177565438651885。主要改善不能归因于 sequential。

| 与 ordinary26 的新任务 calibrated NLL 差 | 均值 | negative | equal | positive |
|---|---:|---:|---:|---:|
| reg_jacobi − ordinary26 | 0.047339320838494 | 0 | 0 | 8 |
| reg_sequential − ordinary26 | 0.047343113794135 | 0 | 0 | 8 |

两个正则臂在全部 8 个 seed 上仍落后 ordinary26。本次真实数组重算的逐 seed 差值保存在 JSON，不是对不可访问的原向量作补造。
与原保留值比较：8 个新任务 calibrated NLL 均值及主效应均值相同；accuracy、order、interaction、alpha 边界计数及声明成本在所列复算精度内一致。原完整数组不可访问，不声称全部 checkpoint、输入或预测文件逐字节等价。

| 臂 | alpha=0 | 0<alpha<1 | alpha=1 | alpha 均值 |
|---|---:|---:|---:|---:|
| ordinary26 | 0 | 10 | 14 | 0.896324724257 |
| reg_frozen | 0 | 17 | 7 | 0.672183819171 |
| reg_jacobi | 0 | 19 | 5 | 0.791470851987 |
| reg_sequential | 0 | 19 | 5 | 0.791460108590 |
| zero_frozen | 3 | 21 | 0 | 0.120486010522 |
| zero_jacobi | 1 | 23 | 0 | 0.069515442146 |
| zero_sequential | 1 | 23 | 0 | 0.068511531679 |

每个未正则更新臂的 1/24 个 alpha=0 是 uniform 回退，不是新增判别能力。保持描述性结论，不新增事后显著性检验、采用或 RSI 主张。

## 5. 成本与复现支出

| 口径 | 本次复现 |
|---|---:|
| 训练 dense MAC | 5790411072 |
| 梯度损失行访问 | 3293184 |
| 校准原模型前向 MAC | 23377920 |
| 确认前向 MAC（含 ordinary warm） | 46835712 |
| alpha 导数 MAC | 965120 |
| 唯一训练 / 校准 / 确认标签 | 2,112 / 3,072 / 6,144 |
| 复现 driver wall seconds | 10.543695989 |
| 复现 child user / system CPU seconds | 19.40708 / 0.360525 |

192 份训练 TRACE 事件重新汇总，并与独立 MAC 公式核对；warmup 在唯一工作账本中只计一次。Dense MAC/operator counter 不是完整 FLOP；相同梯度行预算不代表容量、参数化或 MAC 相同。
复现属于额外支出，不能覆盖或抹除原运行成本。上述 driver 计时不含最初准备、传输/工具延迟及后续归档。独立审阅本体约 1.019802 秒，也不混入研究成本，不作为性能基准。

## 6. 新旧工件与归档完整性

| 工件 | 原运行 SHA-256 | 本次复现 SHA-256 |
|---|---|---|
| CALIBRATION_SEAL.json | 224c563326ee2a4b31c789b34525d1ac1be78775286f4e0b5de9b9ee39f3ef5d | 840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3 |
| FIT_SEAL.json | 9f707acf1b67664a71d95f0a680f6cb12da38c07e3bf849122fb5d37b6b03080 | 11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0 |
| REPORT.json.gz | 25e055fede5b08dac9d1903725c30343b02f1ed4894fdc5133a9dcdbf35ee9a9 | 5b4da8f3eaf7823bd2c02cc52f7b5532f3bc3ecd86ff228d4981f9eda951cd98 |
| RESULT.json | 46f8b65b7c21220a8316ed68b9fb65d333a787d1032222ab429de0092ca0c2b1 | 28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546 |

同源同协议不等于同一执行工件。新路径、进程身份、计时、四个 fit 分区的阶段绑定，以及 Python 3.14.4 / 原说明中的 Python 3.12.16 差异，应与数值结论分开；两次 NumPy 均为 2.3.5。本轮没有原完整包可逐文件 diff，不能把每个不同摘要都归因于浮点或某一种序列化原因。
复现 README 正确声明新执行、非原字节恢复、非新独立确认、不替换历史结果。应保留这一表述，不能改成“原始归档已恢复”。本审阅也没有恢复、重写或运行原组件诊断。

| 新完整归档 | 核对值 |
|---|---|
| 文件名 | regularization_v2_reproduction_complete.zip |
| ZIP bytes | 9637897 |
| ZIP SHA-256 | b7c853f4a8113b3ce75627a86d099dd62701bac786165ced8aa1db8bb4bdb774 |
| Manifest SHA-256 | 3aef7140bfd9fb0cc5a6438649cb3e0e265e8ef804f4a1023100023668a900e3 |
| Payload files / ZIP entries | 1197 / 1198 |
| 未压缩 payload bytes | 14210182 |

独立打开 ZIP，验证成员名唯一、成员集合准确、内嵌 manifest 与外部字节一致，逐成员重新计算 1,197 个 payload 的字节数和 SHA-256；当前 study 的全部 1,165 文件均在包内且字节匹配。ZIP 额外的一个成员是内嵌 manifest。
本项逐成员校验来自 ROG 的实际 ZIP。作者另已报告上传 Git ZIP blob 753d5e67545de0feba550bbabf19c46964999cad、未挂 ref；本审阅没有从 Git 再下载该二进制包。发布验收应绑定上述完整 SHA-256，不能用摘要代替原始数组。

## 7. 审阅交付物

| 文件 | SHA-256 | Git blob SHA |
|---|---|---|
| CHECK.py | 277dec719c08d9b862a18315f6df1b30840fb6e9657b0605e7d164517b439bf3 | 47e05c3b2debeb3783ac84406bc76a7ac317a649 |
| INDEPENDENT_REVIEW_RESULT.json | 7718e59b55b5f7dcc1fa120c08abb2694fac13c226b91a0f868ecabae400c042 | dc0e768a963f42975d72bf803007c227a7092cca |

这些是新写的独立读回材料，不冒充丢失的旧 reviewer。JSON 保留均值、原结果比较依据、逐 seed 差值、alpha 汇总、检查计数、最大偏差、成本与归档身份。
脚本只新增自身输出；再次核验应使用新的独立输出目录并保留先前结果。Git blob 上传仅保存对象；本审阅不创建提交、不更新 ref。

## 8. 整合建议

1. 将完整包发布为明确命名的 ROG 固定协议复现，并与此审阅和 JSON 关联。它提供完整复现材料，但不等于找回原历史字节。
2. 主报告保留源/协议一致、关键结果重现、8 seed 统计单位，同时保留原结果先被查看、追加成本和不同执行工件身份。
3. 不把同 seed 复现计作第二组独立确认，不把样本量改成 16 seed，也不据此为新方法选优或提高显著性。
4. 正则化改善而 ordinary26 仍领先；本复现不解除 HIA 原生训练、真实采用、长期任务收益或 RSI 的剩余依赖。
