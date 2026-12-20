# 固定 32 案例噪声辨识：独立完整复核

**结论：实际证据与独立精确重算一致，保留全部 32 案例、8 个种子统计单位。** 已知噪声修正在三个非零噪声档的预声明平均主终点优于普通 LS；IV 的同一平均次终点也改善，但部分噪声档与个别种子有退化。这是一项已知有限动力学族的参数辨识结果，不关闭原宏观任务概率质量、全局 NDU、自动分化或 RSI blocker。

## 主终点及全部固定对照

每个 seed 先等权平均三个 A>0 档，再对八个 seed 平均；MSE 分母为 256×2^48=2^56。A=0 是功能对照，没有混入主终点。

| arm | 非零 A 平均 MSE | 含 A=0 的平均 MSE |
|---|---:|---:|
| ordinary_native_ls | 0.0058194902671 | 0.00436461770032 |
| known_noise_host_correction | 0.000328350966817 | 0.000246263225113 |
| instrument_u_host | 0.000566839916259 | 0.000425129937194 |
| old_source | 0.346324938692 | 0.346324938692 |
| zero_output | 0.151516789801 | 0.151516789801 |

| 固定比较：前者减后者 | 平均 ΔMSE | 改善/相同/退化 seed |
|---|---:|---|
| known_noise_host_correction − ordinary_native_ls | -0.00549113930028 | 8/0/0 |
| instrument_u_host − ordinary_native_ls | -0.00525265035084 | 8/0/0 |
| instrument_u_host − known_noise_host_correction | 0.000238488949442 | 1/0/7 |
| ordinary_native_ls − old_source | -0.340505448424 | 8/0/0 |
| ordinary_native_ls − zero_output | -0.145697299533 | 8/0/0 |
| known_noise_host_correction − old_source | -0.345996587725 | 8/0/0 |
| known_noise_host_correction − zero_output | -0.151188438834 | 8/0/0 |
| instrument_u_host − old_source | -0.345758098775 | 8/0/0 |
| instrument_u_host − zero_output | -0.150949949884 | 8/0/0 |

## 不利分项完整保留

| A（Q24 整数） | 普通 LS | 已知噪声修正 | IV |
|---|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 83886 | 9.11657682944e-07 | 4.7033743881e-07 | 1.11524512031e-06 |
| 838861 | 0.000108012054261 | 6.35531093304e-05 | 9.73530679065e-05 |
| 3355443 | 0.0173495470893 | 0.000921029453681 | 0.00160205143575 |

A=83886 时，IV 平均 MSE 高于普通 LS，seed 为 1 改善、5 相同、2 退化；A=838861 时，已知噪声修正对普通 LS 为 4 改善、4 退化，IV 为 3 改善、5 退化。A=3355443 时，两者对普通 LS 均为 8 改善。主终点改善主要由最高噪声档贡献；不能把 8/8 平均改善写成所有噪声档或所有案例改善。

三个估计器的全部案例均无 HOLD、无边界裁剪。A=0 时三个估计器都恢复同一 Q8 参数，独立前向 MSE 为零。所有弱矩和参数误差已逐项复核并保留；当前随机面板没有展示退化工具变量或 HOLD 情况，相关保证须另看固定 ABI 夹具。

## 独立性、完整性与实际成本

复核器在读取正式结果前固定为 source-v1；没有导入 producer 的生成器、校正、评分、模型恢复或 native transport。它以物理单位 Fraction 高斯消元独立求 BE 一步和 IV 矩系统，重算全部 4096 条观察的 OLS/IV 整数矩、128 份模型参数 bytes、1024 个保存训练教师状态、1024 个保存评价教师状态、8960 次实际 native 前向帧及全部自由 rollout。原始目标只在保存输入上复算，没有生成额外样本。

全部 17 producer 源、外部 source/fit/result pins、437 个 artifact 记录以及评价前后完整 fit restore 均通过；证据和源 SHA 在复核前后保持相同。OLS 原始 canary bytes 已核对。前向 runtime 的 canary 检查通过由已固定代码和成功 return 记录支持，但前向原始 canary bytes 未保存，不能称已离线逐字节复核。

| 实际工作 | 数量 |
|---|---:|
| native OLS 调用 / 完整矩 fold 行 | 32 / 4096 |
| host 已知噪声扫描 / IV 扫描 | 4096 / 4096 行 |
| 训练 / 评价教师参考步 | 1024 / 1024 |
| native 自由前向 / distinct 参数 rollout | 8960 / 70 |
| 实际评分调用 / 行 / 坐标对 | 78 / 9984 / 19968 |
| LS native 耗时 | 15,249,175 ns |
| 前向 native 耗时 | 206,707,727 ns |
| init + 8 fit + seal + evaluate 的进程 CPU 和 | 11.477887506 s |
| evaluate 自身 wall / CPU | 79.585786892 / 8.249401906 s |
| 本次独立数值复核 wall / CPU | 8.693075225 / 8.594592857 s |

按相同参数与相同输入身份复用预测，alias 没有重复评分；没有把 12288 调用上界填充成实际成本。阶段 wall 相加为 84.570101210 s，仅是阶段时长和，fit 有并发，不能当真实 elapsed span。复核计算另外记账，不扩充样本数。

## 解释与后续边界

修正组额外获知 A，IV 不使用 A；两者均为 host 任意精度原型，不能借普通 LS 的已验 128 位 HIA 库宣称已原生执行。有限比值并不无偏，教师 Q24 舍入仍留下模型残差。这里比较同一组保存观察下的有限样本效果，不是严格算力匹配的估计器竞争，也没有进行显著性检验或修改任何阈值。

这些结果支持继续独立验证未知噪声 IV 的新宽整数算子；仍需新来源 pin、全 ABI 位宽证明、跨行抵消零写 HOLD、实际构建和原生 Fraction 验收。原宏观新任务 NLL 与普通线性对照差距保持原结论，不能由本结果代替。

## Pins

- producer source：29fa42ece419d348843e5467317f7a89734ec44594bdf39d6475313b84d5a524
- FIT_SEAL：4e790efd254b7dbf8ccd4282c603ee8a6758787095bfc81187cd2627626571d5
- original RESULT：5312d40fe5df88dbff22384f99dc0f5c82fd4ac7a69391ce8581a5be0494d45e
- original ARTIFACT_MANIFEST：d85f4831889a882b5591e2b81c61ccebdba8ee053f0f3e8433c88067debef598
- independent source manifest：39f3ca8feb8124020f036b9608602912e7a6f25a6f7a5d445a13fd049c680781
- independent numerical RESULT：784ef53c3a9ecf1669f2e006ea4a87e4e636c49b264481d3597564a4eeca12ec

独立复核首轮通过，没有修改正式研究源码、参数、样本或原始证据。本说明的幅度分项为事后描述，明确不改变已冻结主/次终点。
