# 冻结的解析检查计划

本文件与112行 check_population_bounds.py 是未执行候选；不载入自然样本或此前任何实验数据。
正文 POPULATION_JOINT_ENTROPIC_ZH.md 的统计量词由证明与独审承担，脚本只防止常数/代回的算术错写。

## 输入和范围

- 固定N=16,384用于样本量诊断；独立有限lookup反例固定N=1,024、16,384个可能状态，保证K≤1,024。
- 固定风险η=0.1、1、5，range=1、δ=1/20、M_targets=1、目标ε=0.01。
- 这些参数不来自自然训练结果，不按执行结果改值，不生成随机数据。
- 独立量纲：lookup、rare-bad、Wasserstein cube与point confidence table是不同明确假设下的解析对象，不能混作同一真实law。

## 固定检查

1. 精确 Fraction 核lookup误差14/15与错误半径1/8，以及log40<4的有理充分条件。
2. 精确 Fraction 核ηD=16log2的rare-bad partition比2、全好概率下界49151/65535>1/2。
3. 四项精确幂比较：support∈{1024,16384}、dimension∈{16,32}，核正文W1下界严格>1/8。
4. 以log2>1/2核m4/d8/N16384的单尺度grid半径已饱和为support直径。
5. 三个风险参数各用Decimal100和160计算Hoeffding CE半径、ε0.01所需样本数及ceil代回；
   两精度半径差<1e-70，ceil整数相同，代回点值≤0.01。

第5项是精度诊断，不是有向interval或真实样本量最小值的证明。
脚本输出保留sampling_assumptions_verified、numerical_interval_proved、
population_guarantee_established、candidate_accepted四项false。
所有分布/IID/全域范围/数值误差假设都不由这些常数检查建立。

## 若ROOT决定执行

在新鲜专用目录由ROOT使用正常本地Python3运行一次：
  python3 -I -B check_population_bounds.py --output /absolute/new/path/checks.json
本阶段不自行执行或AST/import候选；不重跑旧Python/Rust，且不启动网络、模型、训练或H。
建议原小算术profile即可：单核、CPU2/3秒、wall10秒、128MiB、输出64KiB；不需新资源框架。
路径必须尚不存在；脚本用xb，失败不覆盖旧输出。父监督保存command/stdout/stderr/exit。
不是自动接受gate。若断言或I/O失败，应保留原失败，不调参数重复；结果不补写为总体保证。

## 当前发布状态

源码与理论可静审；尚无执行命令原件、exit、CPU/RSS或结果JSON。
已发布count/N Rust模块及其真实crate测试状态由ROOT原件另行记录，本计划不覆盖或重算它。
