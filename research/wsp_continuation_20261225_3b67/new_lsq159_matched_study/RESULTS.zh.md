# 完成结果：数值最优性、选择拒绝与完整测试

## 1. 结论及限定

真实五阶段均以原冻结源完成，并取得 trusted succeeded/exit0 和完整输出。科学成功执行与质量通过是两个不同字段：本轮 selection 的全部候选尺度未获资格，TEST 的 30 行联合门及六个 primary 全部失败。最终 D、A 是同一 canonical zero159，不能据此声称两种不同拟合端点的 TEST 能力相同，也不能修改严格 D>A 门。

经验指标有明确权衡。pooled 两 law 的 D/A/zero 相对 E6，J 略好、risk 较低，同时 mean 较低、calls 较高；IID J 更差，OOD J 更好。原规则要求同时满足三预算与严格 J，未因这些权衡改变。来源为 raw/test/ 下六份原字文件以及母代理独立保存结果审计，后者的结果 SHA256 为 36e9a1444bbbfc4a8d77b97eb811d500bac4686aabdcc41be1b90f3e494a1cb3（0 新 PMF/模型）。

## 2. 128-world TRAIN 与共同 teacher

实际构建 57,635 个 physical state、60,984 个 fee 增广节点，生成 45,661 个合法 continuation 行-动作目标。原 Actor 完整 predict 调用 57,635 次，重复 head 重建 57,635 次，230,540 个 head word 逐字一致。完整 learned 图与标签共用，TRAIN 没有独立-law 文件读取、policy PMF 或模型 backward。

128 次受限 DP 及 128 次自由终端诊断 DP 均已在原计数中。保存数据的只读分解给出：

| 保存量 | 值 |
|---|---:|
| 自由终端 teacher root − 固定终端 teacher root | 128/128 精确为 0 |
| 固定 root terminal 的数值选择损失 | 128/128 精确为 0 |
| root continuation option gain 为正 | 71/128 |
| continuation option gain 平均 | 约 0.11142024592529011 |
| continuation option gain 最大 | 约 0.4342179174615826 |
| restricted teacher root value 平均 | 约 0.2003393774183204 |
| 最佳立即 terminal root value 平均 | 约 0.0889191314930303 |
| restricted root actions | WAIT 68、READ 3、SUBMIT_0 31、SUBMIT_1 26 |
| residual F64 写入误差最大 | 约 5.549584806259767×10⁻¹⁷ |
| 理想 residual 写入/相加后受限标签改变 | 51 个节点，分布于 30 个 world |

root value 包含 call，省略共同的 −η/4；这里 η=1。option gain 是固定 learned-law、fixed-η teacher 相对立即 terminal 的差，不是新实际策略 PMF 或受三预算约束的提升。诊断从原 teacher/world 原件读取并做有理算术；没有新 DP、head、模型、fit 或 TEST。详见 [diagnostics/SAVED_ROOT_PUBLIC_FACTS.json](diagnostics/SAVED_ROOT_PUBLIC_FACTS.json) 与 [SIX_COMPONENT_DIAGNOSIS.zh.md](SIX_COMPONENT_DIAGNOSIS.zh.md)。

## 3. 直接谱解与 Adam 的实际拟合

| 项目 | spectral_lsq159 | adam_lsq159 |
|---|---:|---:|
| 封存二次型目标 | 0.007066439602597378 | 0.007718880851118679 |
| 实际参数范数平方 | 约 0.3956508997454639 | 约 0.39565089974546386 |
| 实际球可行 | exact Fraction 通过 | exact Fraction 通过 |
| common λ | 约 0.002638877810567692 | generic certificate 用 0 |
| 优化工作 | 3 eigensolves、96 二分、98 spectral points | 4,096 更新、4,097 目标检查 |
| Adam 所选 step | — | 3,514 |
| model forward/backward、teacher、PMF（fit worker 内） | 均 0 | 均 0 |

direct 原参数 SHA256 为 b66415c0423bbc9d3ed0afd6b34392fa82c2dbe68daa0aa0dea4b6121d20d86e；Adam 为 e7a32f35e623673437d07badc529686d133f6ae8770d5d8c9df4448143c65d55。两者均 1,272 字节。这两个原拟合端点被保留，没有被 selection 的 zero 文件覆盖。

direct 对完整声明球的编译二次型次优差上界约 1.899029107106059×10⁻¹⁵。两个原目标的 exact Fraction 差为约 0.0006524412485213011。由同一问题的 direct 证书，Adam 实际次优差满足

\[
f_A-f_D\le f_A-f^*\le f_A-f_D+\epsilon_D.
\]

所以区间宽度只约 1.899×10⁻¹⁵；比 Adam 自身 λ=0 通用上界约 2.5889 紧得多。后者不是实际性能差。direct 的编译目标比 Adam 低约 8.4525%。该关系使用保存证书与 exact objective，不重新拟合，不把编译目标差解释为 NDU 改善。

原结果：[fit_direct](raw/fit_direct/RESULT.json)、[fit_adam](raw/fit_adam/RESULT.json)。

## 4. Selection：10 个实际 label 的完整描述

下表是 64 个 learned-law world 的完整混合指标，显示数为原 Fraction 区间中点的近似。它不是 population confidence interval；门采用原 outward 端点。

| label | mean | CVaR | logical calls | J | eligible |
| --- | --- | --- | --- | --- | --- |
| e6 | 0.245238624 | 1.216661814 | 6.239069551 | -0.121317525 | 父参考 |
| zero159 | 0.186183565 | 1.219728158 | 6.704044211 | -0.185788916 | false |
| spectral_lsq159__scale1 | 0.182666183 | 1.223438863 | 6.672111734 | -0.189914650 | false |
| spectral_lsq159__scale2 | 0.207216763 | 1.226573866 | 6.504068815 | -0.164467392 | false |
| spectral_lsq159__scale3 | 0.193042748 | 1.227776380 | 5.947933639 | -0.173380684 | false |
| spectral_lsq159__scale4 | 0.175469312 | 1.220433054 | 4.988359675 | -0.179522549 | false |
| adam_lsq159__scale1 | 0.177172981 | 1.223093945 | 6.668642822 | -0.195286933 | false |
| adam_lsq159__scale2 | 0.194486626 | 1.227794976 | 6.429633047 | -0.176758449 | false |
| adam_lsq159__scale3 | 0.184944101 | 1.233586283 | 5.788532800 | -0.181337797 | false |
| adam_lsq159__scale4 | 0.171215437 | 1.226423754 | 4.637492522 | -0.181765427 | false |

两臂每个尺度的 eligible 均为 false。两臂最终选择 scale0/zero159，实际参数字节都是 159 个 F64 +0，SHA256 fbb4fa31c3fa0c14ccb3fe426e39dcad529b17e379309c0adbe27fcc93feba50。选择依据、端点哈希、菜单先于 entropy 的封存及候选 manifest 全保留：[SELECTION_SUMMARY.json](raw/selection/SELECTION_SUMMARY.json)、[CANDIDATES_FROZEN.json](raw/selection/CANDIDATES_FROZEN.json)。

零 residual 没有恢复原 E6 的 terminal head；完整 decoder 仍不同。不能把自动 zero 回退写成“保住父模型质量”。

## 5. TEST：完整 24 行经验混合结果

每个 IID/OOD cohort 有 1,024 个 world；pooled 是它们的等权分布混合。总体统计的独立单位仍为 1,024 对。下表显示原区间中点近似，原 exact Fraction 上下端点位于 [EMPIRICAL_MIXTURE_METRICS.json](raw/test/EMPIRICAL_MIXTURE_METRICS.json)。

| cohort | law | policy | mean | CVaR | logical calls | J |
| --- | --- | --- | --- | --- | --- | --- |
| iid | learned | e6 | 0.233186258 | 1.224308614 | 6.347541531 | -0.136366311 |
| iid | learned | zero159 | 0.195665157 | 1.210434853 | 6.742369951 | -0.174367255 |
| iid | learned | spectral_lsq159 | 0.195665157 | 1.210434853 | 6.742369951 | -0.174367255 |
| iid | learned | adam_lsq159 | 0.195665157 | 1.210434853 | 6.742369951 | -0.174367255 |
| iid | independent | e6 | 0.243740536 | 1.223814483 | 6.347465414 | -0.125687738 |
| iid | independent | zero159 | 0.204214466 | 1.209616122 | 6.742456920 | -0.165614134 |
| iid | independent | spectral_lsq159 | 0.204214466 | 1.209616122 | 6.742456920 | -0.165614134 |
| iid | independent | adam_lsq159 | 0.204214466 | 1.209616122 | 6.742456920 | -0.165614134 |
| ood | learned | e6 | 0.126323960 | 1.291956837 | 2.466262049 | -0.221327870 |
| ood | learned | zero159 | 0.155758961 | 1.089393197 | 2.793196273 | -0.144521301 |
| ood | learned | spectral_lsq159 | 0.155758961 | 1.089393197 | 2.793196273 | -0.144521301 |
| ood | learned | adam_lsq159 | 0.155758961 | 1.089393197 | 2.793196273 | -0.144521301 |
| ood | independent | e6 | 0.137863998 | 1.288522747 | 2.466455269 | -0.208931241 |
| ood | independent | zero159 | 0.169948871 | 1.085530430 | 2.793392773 | -0.129367665 |
| ood | independent | spectral_lsq159 | 0.169948871 | 1.085530430 | 2.793392773 | -0.129367665 |
| ood | independent | adam_lsq159 | 0.169948871 | 1.085530430 | 2.793392773 | -0.129367665 |
| pooled | learned | e6 | 0.179755109 | 1.259271143 | 4.406901790 | -0.179131695 |
| pooled | learned | zero159 | 0.175712059 | 1.195447554 | 4.767783112 | -0.170827660 |
| pooled | learned | spectral_lsq159 | 0.175712059 | 1.195447554 | 4.767783112 | -0.170827660 |
| pooled | learned | adam_lsq159 | 0.175712059 | 1.195447554 | 4.767783112 | -0.170827660 |
| pooled | independent | e6 | 0.190802267 | 1.257594496 | 4.406960342 | -0.167665960 |
| pooled | independent | zero159 | 0.187081668 | 1.192613808 | 4.767924847 | -0.158751032 |
| pooled | independent | spectral_lsq159 | 0.187081668 | 1.192613808 | 4.767924847 | -0.158751032 |
| pooled | independent | adam_lsq159 | 0.187081668 | 1.192613808 | 4.767924847 | -0.158751032 |

母代理独立 exact-Fraction 摘要确认：pooled learned-law 的 J 改善约 +0.0083040，mean 差约 −0.0040430、calls 增约 0.360881；independent-law 的 J 改善约 +0.0089149，mean 差约 −0.0037206、calls 增约 0.360965。这同时保留了标量 J 的经验优势与预算冲突。

**计算次数与分布身份分别记账。** 16,384 是实际完成的条件 PMF 计算请求数。原输出含 2,048 个 world record、每个两 law；只读 collector 逐一核对 4,096 个 law-record，其中 D、A、zero 的保存 PMF 对象全部相同。动作/edge cache 降低重复算术，但没有据参数同一重写科学计数或省略比较。没有从 16,384 个 PMF 宣称 16,384 个独立样本。

## 6. 30 个联合门与六 primary

全部 30 个 cohort/law/comparison 组合原字保留：[PAIRED_STATISTICS.json](raw/test/PAIRED_STATISTICS.json)。六个 primary 为：

| law | pooled comparison | mean LCB | risk reduction LCB | calls reduction LCB | J LCB | joint pass |
| --- | --- | --- | --- | --- | --- | --- |
| learned | spectral_lsq159 − e6 | -0.213191116 | -1.266423261 | -0.926377606 | -0.539060707 | false |
| learned | spectral_lsq159 − zero159 | -0.194786576 | -1.362311456 | -0.383186706 | -0.539196307 | false |
| learned | spectral_lsq159 − adam_lsq159 | -0.194786576 | -1.362311456 | -0.383186706 | -0.539196307 | false |
| independent | spectral_lsq159 − e6 | -0.213672633 | -1.261211822 | -0.926470685 | -0.538240295 | false |
| independent | spectral_lsq159 − zero159 | -0.194786576 | -1.358935193 | -0.383186706 | -0.538352241 | false |
| independent | spectral_lsq159 − adam_lsq159 | -0.194786576 | -1.358935193 | -0.383186706 | -0.538352241 | false |

此表的 LCB 同时涉及有限样本宽度、固定候选 η 的保守 CVaR 比较和 grid penalty；负 LCB 不等于对应真实效果必为负。D=A=zero 的行为身份又给出另一个确定事实：本轮所选 D 相对 A 不能满足严格正改善。因此不通过严格 D>A 是冻结选择输出的结果，不是需要改门才有意义的“测试异常”。

[PRIMARY_ENDPOINTS.json](raw/test/PRIMARY_ENDPOINTS.json) 的 all_six_finite_sample_gates_pass=false，原样保留。没有根据 TEST 更新尺度、η、权重或停止规则。

## 7. 完整性和范围

保存数据 collector 对 3,082 个 TEST sealed payload、14,153,804 字节做前后哈希核对；检查 2,048 个 pair/source/candidate 映射、30 唯一报告组合、六 primary 逐行一致与 24 经验行。它不重复执行统计引擎或模型。母代理另做门算术与描述性 Fraction 审核，未重新计算 PMF。

私有完整归档为 38,995,076 字节，SHA256 a9cffc925331d080870f415aacbf1a4dcdc7f2b52c204b1cc64449919d223708，3,831 成员，其中 3,830 个 payload、展开 80,072,336 字节。原 source before/during/after、ZIP CRC 与逐成员 SHA 均核对通过；整套环境、大型训练 wheel、target 和整仓副本不混入此包；嵌套准备包仍保留已冻结的 18,638B threadpoolctl 小依赖 wheel。归档包含准备包中的原资格首败，不把失败覆盖成成功。

本轮结果明确关闭“这套固定 LS/尺度管线是否已通过质量门”的问题：答案是否。它没有证明所有直接权重编辑都失败，也没有证明所有 159 参数策略都不能改进，更没有对真实交易模型作收益结论。
