# 有限支持随机硬输出梯度：实际结果

新增研究模块将固定有限硬输出分布的参数梯度接入原两原子cubic/tanh C0，再经action CE与context CE回传共享encoder、四模态概率头和controller。

复现命令：`python run_qualification.py`。实际本机CPU运行exit 0，26项资格通过，耗时0.737秒；没有native、外部模型或Colab/Kaggle调用。

| 对象 | 实际结果 |
| --- | ---: |
| 模型参数 | 54 |
| 唯一hard bundle | 32，两个context各16 |
| terminal节点 / 支持点计数 | 18 / 288 |
| 全参数两步长FD最大绝对误差 | 7.061168273356233e-12 |
| 基线递归NDU | 0.8202384452579125 |
| 固定1/16全参数单步后NDU | 0.8202613857511259 |
| 全参数单步增益 | 2.294049321338587e-5 |
| encoder-only增益 | 1.6366450346083639e-6 |
| generator-only增益 | 8.503033764872825e-7 |
| controller-only增益 | 2.0451655993958262e-5 |

四个候选和步长在运行前固定，全部保留；没有按结果选步长或将单步改进称为全局最优。270次目标求值含216次全坐标FD、16次方向FD、四候选及确定性硬解码对照。

三种错误反传的L2偏差被检出：删除hard-terminal分布链为0.004504220761053042；将C0 child credit换成physical probability为0.0006281263690656021；将context posterior换成等权平均为0.0004881932959940425。

确定性hard decoder的16个generator参数在不跨决策边界的FD中全部为零；随机硬分布的generator gradient norm为0.0036884905570164273。改变硬输出概率与将hard argmax宣称可微是不同命题。

## 来源与范围

fixture提取原B2 shared的8组weights/increments/coefficients和rational fees。原公开结果SHA256为1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a；source/row identity随文件保存，没有重跑或覆盖原实验。

本次encoder和payload是明确的微型构造夹具：UTF-8字符串与精确整数tensor tuple，经JSON wire回读后评分。没有生成音乐、音频文件、实际图像或视频模型内容。它验证discrete payload law接线，不是真实全模态foundation model或新自然数据效果。

tiny encoder真实参与54参数反传；原845542词MM4和foundation encoder不在执行范围。原event law和coefficients冻结；可见state transition是明示构造函数，不是原Hepta physical kernel运行。

terminal CE是新增显式随机目标，eta=4；单步前后使用同一新目标。原确定性MM4目标没有更名或修改。新sampler/encoder及枚举工作未校准进原tariff，不能宣称真实部署净收益。

从保存基线Stop action values独立求context CE得0.9064145141378895；基线dynamic低0.08617606887997709。**本次证明接线及同目标单步改进，没有证明动态胜过同模型静态/立即输出。**

## 交付内容

- finite_hard_ndu.py：硬评分、分布节点、原形C0、全局正反向、共享网络。
- run_qualification.py：固定资格、所有方向/候选、遗漏链负对照。
- fixture.json：运行前新profile、构造数据、原B2 law/fee来源。
- THEORY_ZH.md：导数命题、费用链、采样偏差、固定外部J的训练分组。
- RUN.json：执行源哈希、环境、固定矩阵。
- RESULT.json：完整参数/梯度/FD/候选/负对照/26项结果。
- HARD_PAYLOADS.json：全部hard bundles及精确有理评分。

下一步是接真实有界候选生成器及grad-enabled encoder。扩大支持需新枚举/采样预算、偏差方差和成本合同，同信息同参数同预算的Direct/Stop对照。
