# 波形直接输入的六词状态模型

[方案](PLAN_ZH.md)允许在开发区比较后冻结。本轮只用了开发折 2 和 3 拟合，开发折 4 选择，尚未接触六词留出预测或成绩。同批人的独立颜色任务汇总已读。所有配置记录见[初筛](pilot.json)和[状态数、正则及温度试验](pilot_scale.json)。

## 直接填数

词表中的每个词有 h 个依次推进的状态，每个状态停留至少一拍，首尾及每对相邻词之间可有一次几何长度的空段。词内按帧中心相对词长的比例给开发观测分配状态，短词可有空箱。分母采用实际占用数，任何训练状态缺样都停止拟合。按训练段的词长给出停留概率，空段另外估计出现和终止概率。用对齐写入有监督的状态均值及合并协方差。没有识别梯度、反向传播或迭代估计词界。

设 $m_j$ 是状态中心，$m_0$ 是共用静音中心，$S$ 为合并类内协方差，$D$ 为其对角阵，方差下限为 $10^{-14}$。权重和偏置直接写成

$$w_j=[(1-r)S+rD]^{-1}(m_j-m_0),\quad b_j=-w_j^\top(m_j+m_0)/2.$$

对每拍使用 $T(w_j^\top x+b_j)$。静音分数为零，原因是所有路径都消耗整句全部帧，按帧减去相同静音对数分数不改变最大路径。时长项不乘 T。路径状态携带已选词的五位序号，接上新词时左移五位，最多占三十位。每个槽结束只保留当前最优路径，因为后面转移不再依赖更早的词。词末、转停和无停转移统一计入。对 36 个独立短样本穷举 16,128 个分割，逐段穷取词汇，最佳标签均相同，最大分差 $1.78\times10^{-15}$。另 9 个过短样本拒绝。[核对](viterbi_test.json)只覆盖合成路径。

## 结果

各臂使用 155 个通道，共用 31 个原始量、31 个双曲正切变换、31 个一阶差分与 31 个二阶差分。额外 31 个通道分别取前 6 拍、前后 6 拍之和、母核去掉线性直连的 27 个隐藏量加 4 个物理记忆，或 27 个隐藏残差的一步差分加 4 个物理记忆。每段重置母核，数值端口 0 恒为零。六状态、r 为 0.08、T 为 0.12 时，四臂整句依次为 466、487、423、475 / 1100。把状态数、正则与温度共同改变，九状态、0.08、0.18 时普通双侧上下文为 521，隐藏残差差分为 489。普通上下文更好。没有由此选择较弱单向对照。[独立时长对照](DURATION_DEV_ZH.md)单列。

## 核对

先按[开发数据准备](DURATION_DEV_ZH.md)生成私有 six_dev.npz。将上级 lombard 中的 grid_stem.py 和 grid_sound.py 纳入 Python 模块搜索路径。STEM 指向方案所用的 hepta_hcsn_leased_stem_v1.npz。以下两个试验分别在不同空目录保存 trial.json。数值测试环境和实际权重舍入采用 CPU。

~~~sh
python3 -I -B six_viterbi_test.py | cmp - viterbi_test.json
export PYTHONPATH="$PWD/../lombard"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -c 'import numpy as np,sys
from pathlib import Path
from grid_stem import load_core
from six_screen import trial
with np.load(sys.argv[1],allow_pickle=False) as z:
    c=load_core(sys.argv[2])
    trial(dict(z),c,Path(sys.argv[3]))
    trial(dict(z),c,Path(sys.argv[4]),modes=("context","motion"),config=((6,.02,.045),(6,.02,.22),(9,.02,.08),(9,.08,.18),(11,.035,.14)))' "$PRIVATE/six_dev.npz" "$STEM" "$OUT1" "$OUT2"
~~~
