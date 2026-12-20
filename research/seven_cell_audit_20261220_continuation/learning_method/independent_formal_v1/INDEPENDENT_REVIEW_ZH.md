# Macro replay 正式结果：独立复核与质量诊断

**证据与数值复核 PASS；概率质量、旧任务保持和强对照竞争力尚未闭合。** 固定主要比较的新任务 calibrated coupled − uniform NLL 为 −0.00021733259007196415，均值方向稍好，但 8 seed 仅 3 个较好、5 个较差。coupled 新任务 NLL 0.692929847970 很接近 log(2)=0.693147180560；ordinary26 为 0.593180015725，全部 8 seed 优于 coupled。不能把审计器 PASS 或均值负号当成研究目标达成。

## 独立性和覆盖

未导入实验包、生成器或原校准/metrics函数。独立重建完整 MEM/GRU episode 前向，复核 NPZ/Adam、peer 顺序与时钟；从保存的实际 source 和训练行重演普通线性 warmup128+replay256步。神经反向更新没有逐步独立重演，不能扩大此项验证范围。保存的校准查询和候选分数全部重算，没有重拟 alpha、换 seed 或生成新确认。

24 case 全保留、统计单位8 seed；不能把3rho变成24个独立样本。每 seed 旧/新任务各384行，确认共6144行。最大数值差异 4.9737991503207013e-14；核对72 sealed目录、888 sealed文件、192保存面板；完整工件1088文件、29029901字节，清单另179450字节。

## 全部 profile 分数

| profile | 宏观 NLL | 旧 NLL | 新 NLL | 新 Brier | 新 accuracy | 新 ECE10 |
| --- | --- | --- | --- | --- | --- | --- |
| uniform:uniform | 0.693147181 | 0.693147181 | 0.693147181 | 0.250000000 | 0.517903646 | 0.039388021 |
| frozen_joint:raw | 1.234960799 | 1.000950116 | 1.468971481 | 0.391989588 | 0.509114583 | 0.353654779 |
| frozen_joint:calibrated | 0.682766935 | 0.659499971 | 0.706033899 | 0.255852957 | 0.509114583 | 0.079873515 |
| ordinary26:raw | 0.581134102 | 0.566133122 | 0.596135083 | 0.206050657 | 0.667968750 | 0.044358452 |
| ordinary26:calibrated | 0.580531019 | 0.567882022 | 0.593180016 | 0.204919776 | 0.667968750 | 0.041108470 |
| parallel_joint:raw | 2.579504562 | 2.529592615 | 2.629416508 | 0.406479724 | 0.553710938 | 0.395566202 |
| parallel_joint:calibrated | 0.682463530 | 0.671953005 | 0.692974055 | 0.249406548 | 0.554687500 | 0.061979448 |
| coupled_joint:raw | 2.584100654 | 2.533655037 | 2.634546270 | 0.406146592 | 0.556640625 | 0.396438198 |
| coupled_joint:calibrated | 0.682451657 | 0.671973465 | 0.692929848 | 0.249386186 | 0.557617188 | 0.063240187 |

NLL/Brier 为 proper scores；ECE 为有限样本固定十箱诊断，不能替代 proper scores 或跨组直接相加。uniform 遵循 tie=class0，实测 accuracy 不必为0.5。

## 主要比较的全部8 seed

| seed | coupled 新 NLL | coupled−uniform | ordinary26 新 NLL |
| --- | --- | --- | --- |
| 2026122091 | 0.677488047 | -0.015659133 | 0.617908266 |
| 2026122092 | 0.662497399 | -0.030649782 | 0.523512525 |
| 2026122093 | 0.702483785 | 0.009336605 | 0.575886414 |
| 2026122094 | 0.700770407 | 0.007623226 | 0.604148110 |
| 2026122095 | 0.696773178 | 0.003625998 | 0.604761928 |
| 2026122096 | 0.678158816 | -0.014988365 | 0.582076306 |
| 2026122097 | 0.712830684 | 0.019683504 | 0.588086428 |
| 2026122098 | 0.712436467 | 0.019289287 | 0.649060147 |

只报告描述性配对结果，不追加显著性检验或事后成功门槛。

## 旧新任务、分布和rho分项（NLL）

| 分组 | uniform | frozen校准 | ordinary26校准 | parallel校准 | coupled校准 |
| --- | --- | --- | --- | --- | --- |
| task0_family0 | 0.693147181 | 0.662513052 | 0.573367146 | 0.672636070 | 0.672614331 |
| task0_family1 | 0.693147181 | 0.656486890 | 0.562396899 | 0.671269941 | 0.671332599 |
| task1_family0 | 0.693147181 | 0.708594115 | 0.595067680 | 0.687385265 | 0.687382161 |
| task1_family1 | 0.693147181 | 0.703473683 | 0.591292351 | 0.698562846 | 0.698477535 |
| gaussian | 0.693147181 | 0.685553584 | 0.584217413 | 0.680010667 | 0.679998246 |
| shifted_laplace | 0.693147181 | 0.679980286 | 0.576844625 | 0.684916393 | 0.684905067 |
| rho0 | 0.693147181 | 0.682221128 | 0.507204999 | 0.675514330 | 0.675467402 |
| rho1 | 0.693147181 | 0.683548598 | 0.611019647 | 0.688013505 | 0.687968773 |
| rho2 | 0.693147181 | 0.682531078 | 0.623368411 | 0.683862756 | 0.683918794 |

task0旧、task1新；family0 Gaussian、family1 shifted Laplace。GROUP_REVIEW与QUALITY_DIAGNOSTIC保留全部raw/calibrated各项指标，不删除不利分项。

## 全部预声明配对比较

| 左减右（负为较好） | 均值 | 较好seed | 较差seed | 相等seed |
| --- | --- | --- | --- | --- |
| new_calibrated_coupled_joint_minus_ordinary26_brier | 0.044466411 | 0 | 8 | 0 |
| new_calibrated_coupled_joint_minus_ordinary26_nll | 0.099749832 | 0 | 8 | 0 |
| new_calibrated_coupled_joint_minus_parallel_joint_brier | -0.000020361 | 6 | 2 | 0 |
| new_calibrated_coupled_joint_minus_parallel_joint_nll | -0.000044207 | 6 | 2 | 0 |
| new_calibrated_coupled_joint_minus_uniform_brier | -0.000613814 | 3 | 5 | 0 |
| new_calibrated_coupled_joint_minus_uniform_nll | -0.000217333 | 3 | 5 | 0 |
| new_calibrated_ordinary26_minus_uniform_brier | -0.045080224 | 8 | 0 | 0 |
| new_calibrated_ordinary26_minus_uniform_nll | -0.099967165 | 8 | 0 | 0 |
| new_calibrated_parallel_joint_minus_uniform_brier | -0.000593452 | 3 | 5 | 0 |
| new_calibrated_parallel_joint_minus_uniform_nll | -0.000173125 | 3 | 5 | 0 |
| raw_old_change_coupled_joint | 1.532704921 | 0 | 8 | 0 |
| raw_old_change_ordinary26 | 0.010555577 | 0 | 8 | 0 |
| raw_old_change_parallel_joint | 1.528642499 | 0 | 8 | 0 |

## 校准参数

| arm | 最小alpha | 中位 | 最大 | alpha0 | alpha1 | 模型数 |
| --- | --- | --- | --- | --- | --- | --- |
| coupled_joint | 0.000000000 | 0.058749270 | 0.146205276 | 1 | 0 | 24 |
| frozen_joint | 0.004022879 | 0.108668540 | 0.323147611 | 0 | 0 | 24 |
| ordinary26 | 0.648906131 | 1.000000000 | 1.000000000 | 0 | 18 | 24 |
| parallel_joint | 0.000000000 | 0.058670743 | 0.146006956 | 1 | 0 | 24 |

## 解释与剩余质量问题

coupled的alpha中位数约0.05875；raw新任务NLL约2.635，校准后0.69293。原始概率远差于uniform，大幅压缩幅度后才接近uniform，与过度自信和泛化不足一致。具体优化器、表示、容量或正则化的因果贡献尚未隔离。正alpha保持分类符号，alpha=0的一个case退化为uniform，accuracy可略有变化。

coupled比parallel的新任务NLL低约0.000044207、Brier低约0.000020361，两项均6/8seed方向较好。此量级不能证明耦合已产生实质优势，也不证明二者等价。ordinary26在两个proper score上均8/8seed优于coupled。

旧任务raw coupled由frozen的1.000950116升至2.533655037，8/8seed更差；各自校准后由0.659499971升至0.671973465，差+0.012473494322，7/8seed更差。这是标记为后验的诊断，不改主要指标。固定终点quality profile未经过旧raw owner guard，不能继承准入资格。

ordinary source旧任务raw NLL为0.555577546，replay后0.566133122，8/8seed上升。但macro权重使每个分离context块的有效ridge系数由λ变为2λ，不能全归为干扰/遗忘。下降证明约束实际warm-start正则目标J，不可套用零初始化时训练损失≤log(2)的结论。

## 共同信息、行访问与实际成本

所有方法读取同一64旧+24新行，按任务各1/2归一。新阶段各可训练arm均22528梯度损失行访问：joint两模块各128全批次子步，ordinary256步。对齐公开信息与行访问不等于对齐参数先验、容量、正则化或实际MAC。

| 训练部分 | 每case dense MAC | 24case |
| --- | ---: | ---: |
| 共同neural warmup | 18424256 | 442182144 |
| ordinary warmup | 444314 | 10663536 |
| ordinary新阶段 | 1212074 | 29089776 |
| parallel新阶段 | 50542040 | 1213008960 |
| coupled新阶段 | 50789848 | 1218956352 |
| 训练合计 | 121412532 | 2913900768 |

| 成功阶段 | 实际dense MAC |
| --- | ---: |
| training | 2913900768 |
| calibration | 12298240 |
| confirmation | 23537664 |
| successful_stages_total | 2949736672 |
| failed_invocations_known | 0 |

新阶段coupled/ordinary MAC比41.903257；coupled比parallel每case多247808，共5947392。没有padding；shared warmup只按实际执行计一次。其他scalar/nonlinear/数据访问/校验账本均保留，dense MAC不等同完整硬件指令或FLOP。

封存科学运行retained_failures=[]、failed_invocations_known=0，只覆盖这些科学invocation，不把平台控制、取消、传输或此前未知状态解释为零成本。Python启动、归档上传及provider控制开销另查外部收据。

## 结论适用范围

本轮支持共同信息与按任务平衡目标被真实执行、独立复算；普通线性对照在此有限生成族内有更好质量与成本。replay和共同目标一起改变，未隔离各自因果效果。生成器的条件规则属于ordinary26所含线性族，不能推广为GRU对任意时序任务无用，也不能宣称细胞组合超越普通agent或实现RSI。

后续先固定诊断问题，隔离表示/容量、正则化、共同目标等因素，保留等信息与真实成本的普通强对照。本确认集只能记录本轮现象，不能重拟alpha、选新超参数、丢弃较差seed或重写主要比较。新实验需新固定协议及独立确认。

## 工件与生成记录

INDEPENDENT_REVIEW.json为机器结论；GROUP_REVIEW、PAIRED_COMPARISONS、ALPHA_REVIEW、FIT_REPLAY、PANEL_REVIEW、READ_MANIFEST保留完整细节；SOURCE_SNAPSHOT保留审计源。外部启动收据在相邻independent-review-formal-v1_RUN.json。QUALITY_DIAGNOSTIC与本文只解释同一封存结果，不替换原始指标。

报告构造首次命令有静态括号错误，Python未执行任何语句、未生成工件。修正文档构造后成功，没有重跑数值审计；中途被消息打断的工具调用未dispatch。

记录的核心CPU：fit 116.424496798s；calibrate 3.892044750s；confirm 10.189887044s。审计另用CPU 8.314117720s、内部wall 8.359808109s，不计入原训练MAC。
