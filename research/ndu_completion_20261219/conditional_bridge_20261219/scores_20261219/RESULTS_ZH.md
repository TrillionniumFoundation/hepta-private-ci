# Conditional bridge 冻结开发实验独立评分

本次使用已经在早期研究中查看过的同一 cohort，属于开发性方法实验，不是 fresh held-out confirmation。所有 checkpoint 与 2,016 条输出先冻结；评分期间不修改训练、步数、超参数或输出。

模型为二阶 ASCII 自回归生成器，848,350 个 logits；initial 已经用训练集计数初始化。conditional_nll 与 ndu 从同一初值训练各 100 步。三枚采样种子只是同一 checkpoint 的输出抽样，不是三个独立训练。MAP 是确定性最优路径，单独列出。

## 实际生成输出

缺字正确率只计算原输入的缺失位置；整句正确要求逐字完全一致。约束合规与语义恢复分别记录。以下所有抽样重复均保留，不能把 96 次输出当作 96 个独立上下文。

| Split | Arm | Mode | Outputs / contexts | Valid | Exact captions | Missing accuracy | Byte edit quality | Generation wall s |
|---|---|---|---:|---:|---:|---:|---:|---:|
| train | initial | local | 96 / 32 | 96 | 1 | 0.30073117 | 0.70458543 | 0.097422 |
| train | initial | bridge | 96 / 32 | 96 | 37 | 0.83074061 | 0.92718367 | 0.213449 |
| train | initial | map | 32 / 32 | 32 | 21 | 0.90248827 | 0.95606896 | 0.044438 |
| train | conditional_nll | local | 96 / 32 | 96 | 4 | 0.32275546 | 0.70991513 | 0.092777 |
| train | conditional_nll | bridge | 96 / 32 | 96 | 90 | 0.98541667 | 0.99372997 | 0.203479 |
| train | conditional_nll | map | 32 / 32 | 32 | 31 | 0.99218750 | 0.99687500 | 0.037019 |
| train | ndu | local | 96 / 32 | 96 | 4 | 0.33179707 | 0.71363258 | 0.173056 |
| train | ndu | bridge | 96 / 32 | 96 | 90 | 0.98601190 | 0.99388021 | 0.411526 |
| train | ndu | map | 32 / 32 | 32 | 31 | 0.99218750 | 0.99687500 | 0.087197 |
| calibration | initial | local | 96 / 32 | 96 | 0 | 0.21245214 | 0.66142827 | 0.145099 |
| calibration | initial | bridge | 96 / 32 | 96 | 0 | 0.41673829 | 0.74961692 | 0.368423 |
| calibration | initial | map | 32 / 32 | 32 | 1 | 0.43302723 | 0.75612546 | 0.071307 |
| calibration | conditional_nll | local | 96 / 32 | 96 | 0 | 0.20030489 | 0.65470439 | 0.082837 |
| calibration | conditional_nll | bridge | 96 / 32 | 96 | 1 | 0.44974544 | 0.76405135 | 0.197295 |
| calibration | conditional_nll | map | 32 / 32 | 32 | 1 | 0.46898004 | 0.77320101 | 0.038220 |
| calibration | ndu | local | 96 / 32 | 96 | 0 | 0.19387358 | 0.65273549 | 0.105127 |
| calibration | ndu | bridge | 96 / 32 | 96 | 1 | 0.46357756 | 0.77050673 | 0.339114 |
| calibration | ndu | map | 32 / 32 | 32 | 1 | 0.46203560 | 0.76975840 | 0.069272 |
| sealed_test | initial | local | 96 / 32 | 96 | 0 | 0.22008814 | 0.66957370 | 0.090588 |
| sealed_test | initial | bridge | 96 / 32 | 96 | 3 | 0.43477704 | 0.75887246 | 0.231416 |
| sealed_test | initial | map | 32 / 32 | 32 | 2 | 0.46961852 | 0.77171165 | 0.043609 |
| sealed_test | conditional_nll | local | 96 / 32 | 96 | 0 | 0.23167377 | 0.67469758 | 0.119221 |
| sealed_test | conditional_nll | bridge | 96 / 32 | 96 | 4 | 0.44094567 | 0.76078505 | 0.382519 |
| sealed_test | conditional_nll | map | 32 / 32 | 32 | 2 | 0.47025932 | 0.77203827 | 0.068352 |
| sealed_test | ndu | local | 96 / 32 | 96 | 0 | 0.24758317 | 0.67995632 | 0.083719 |
| sealed_test | ndu | bridge | 96 / 32 | 96 | 5 | 0.46794452 | 0.77172741 | 0.203455 |
| sealed_test | ndu | map | 32 / 32 | 32 | 1 | 0.46486497 | 0.77063895 | 0.042510 |

## 完整条件分布的精确有限模型值

以下针对 bridge 条件生成分布，而不是局部 mask 分布或 MAP。先对各上下文求 Zrisk/Zvalid，再平均这些比值，最后计算 −log(mean ratio)/2。第一矩动态规划另算期望缺字正确率；全句正确的条件概率也由参考路径概率除以有效路径配分函数得到。

| Split | Arm | Contexts | Conditional CE, rho=2 | Expected missing accuracy | Mean exact-caption probability |
|---|---|---:|---:|---:|---:|
| train | initial | 32 | 0.7908455943 | 0.8408226210 | 0.4497551159 |
| train | conditional_nll | 32 | 0.9686298639 | 0.9783060106 | 0.913923556 |
| train | ndu | 32 | 0.9805575947 | 0.9847061898 | 0.9247385778 |
| calibration | initial | 32 | 0.3838956292 | 0.4268186474 | 0.01560292987 |
| calibration | conditional_nll | 32 | 0.4082538996 | 0.4524303469 | 0.01193855572 |
| calibration | ndu | 32 | 0.4102569140 | 0.4557785803 | 0.01325706865 |
| sealed_test | initial | 32 | 0.3846017621 | 0.4355630417 | 0.02434075907 |
| sealed_test | conditional_nll | 32 | 0.3926659619 | 0.4485082272 | 0.04609458747 |
| sealed_test | ndu | 32 | 0.4031141153 | 0.4594309651 | 0.04099019368 |

## 成本、身份与解释限制

原实验总流水线 wall 136.555950 秒、CPU 132.721278 秒；该总量已经包含训练、checkpoint 保存、生成等步骤，不能再与分项相加。实际生成分项 wall 4.042447 秒、CPU 4.018260 秒。
独立评分用 wall 8.047210 秒、CPU 7.987381 秒，属于事后评估成本，不计入生成延迟。
initial 的原记录拟合 wall 0.006219 秒、CPU 0.006219 秒；参数改变 0 个。
conditional_nll 的原记录拟合 wall 68.987965 秒、CPU 65.655713 秒；参数改变 370851 个。
ndu 的原记录拟合 wall 61.584002 秒、CPU 61.138709 秒；参数改变 370852 个。

完整逐例、每种子、每参与者统计及同种子配对差异分别保存在 ACTUAL_OUTPUT_METRICS.csv、ACTUAL_GROUP_SUMMARIES.csv、EXACT_CONDITIONAL_CONTEXTS.csv、EXACT_CONDITIONAL_GROUPS.csv 和 PAIRED_GROUPS.csv；SUMMARY.json 保留原训练记录及成本。配对采样的种子相同，但不同参数改变逆采样映射，不能视作同一个确定性输出。顺序运行的 wall 差异没有随机化时间控制。

这里的精确指有限状态路径求和算法，不是浮点区间认证。所有计算使用 float64；没有新总体置信区间，也没有把有限文本生成器的表现外推为全模态大模型能力。局部 mask、完整 bridge 和 MAP 是不同推理策略；只有 bridge 的有限模型分布得到上述配分函数评估。

固定输出身份：03d349225472d4e9e509746b35e461f70c17a9090a21c80c950d24cc47a77086；评分器身份：9b01b2e8af21741d897055e9736a1fe0b5d0e59465b13f839360a89b64cbcb48。ADMISSION_PASSED.json 记录在首次目标文件读取前通过的核验，TARGET_IDENTITIES.json 记录读取目标前逐一验证的原始 selection 身份。

数据为 EPIC-KITCHENS annotation-derived text，CC BY-NC 4.0；保留 ../generative_controller/DATA_ATTRIBUTION.md。
