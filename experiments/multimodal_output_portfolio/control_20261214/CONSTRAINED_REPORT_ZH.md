# 质量概率约束下的有限生成策略优化

状态：**complete**。冻结协议 SHA-256：21ef3354eb110aaf297635c61eb06e551742c4e6b85d9cfee153941fbafe5cca。

固定既有128个context、B=5/H=4、整数终端质量≥40、成功概率≥0.9。对每个context都实际提交expected与eta=2 entropic两个LP，包括全部此前不可行的context。没有重训、新context或新泛化区间。

## 为什么这个LP优化了所声明的完整路径目标

状态是四个动作累计调用次数n和当前质量bit状态s；sum(n)≤4，累计注册费用为n·price。节点动作occupation x≥0满足流守恒：初始节点的流出减流入等于一单位概率流，其余节点为零。emit终端质量达标的occupation之和≥0.9。初始抽签与后续动作随机性均属于完整轨迹分布。

emit收益R=G(s)−n·price−emit_price。expected LP终端系数为−R；entropic LP终端系数为exp(−2R)，refine系数为零，因为费用已经通过累计counts在最终收益中扣一次。固定已知context时，CE=−log(E exp(−2R))/2严格随指数矩下降，故矩LP最小化等价于该条件CE最大化。这里没有线性相加单步CE。

任意完整策略诱导可行occupation。反向将每个节点的非负occupation按流出量归一化得到随机反馈policy；零流节点默认emit。DAG上的前向归纳恢复这些occupation，所以流LP与允许随机反馈的原始有限策略问题等价。累计counts确保被合并的历史具有相同未来动力学和已支付费用；少了这个状态，entropic目标一般错误。

LP强对偶只对这些有限可行线性问题成立；数值最优结论附带本报告的求解器状态和残差容差，不是一般NDU或非凸神经网络训练的全局最优性证明。

## 独立完整策略枚举例

H=1只有立即emit和refine后emit两个确定完整策略。refine成功率0.8、费用0.9，故收益为0.1或−0.9；立即emit收益0。质量成功率≥0.6要求refine混合权重a≥0.75。expected收益为−0.1a，指数矩为1−a+a(0.8exp(−0.2)+0.2exp(1.8))；两目标都在a=0.75最优。因此expected收益−0.075，矩为0.25+0.6exp(−0.2)+0.15exp(1.8)。独立三节点flow LP与这些手算结果比较；要求成功率0.9时，两个策略及其所有混合都不可行。

## 数值结果

全部context分类：{'feasible': 11, 'infeasible': 117, 'unknown_or_failed': 0}。

| Context | 最大可达质量概率 | Expected状态 | Entropic状态 |
|---:|---:|---|---|
| 0 | 0.849437629 | infeasible | infeasible |
| 1 | 0.793179828 | infeasible | infeasible |
| 2 | 0.848317861 | infeasible | infeasible |
| 3 | 0.899522797 | infeasible | infeasible |
| 4 | 0.570843958 | infeasible | infeasible |
| 5 | 0.684408582 | infeasible | infeasible |
| 6 | 0.497308101 | infeasible | infeasible |
| 7 | 0.799411577 | infeasible | infeasible |
| 8 | 0.615777739 | infeasible | infeasible |
| 9 | 0.495337605 | infeasible | infeasible |
| 10 | 0.790070065 | infeasible | infeasible |
| 11 | 0.773944962 | infeasible | infeasible |
| 12 | 0.445840741 | infeasible | infeasible |
| 13 | 0.636151518 | infeasible | infeasible |
| 14 | 0.799786228 | infeasible | infeasible |
| 15 | 0.926926459 | optimal | optimal |
| 16 | 0.778552600 | infeasible | infeasible |
| 17 | 0.764700795 | infeasible | infeasible |
| 18 | 0.788910985 | infeasible | infeasible |
| 19 | 0.851398759 | infeasible | infeasible |
| 20 | 0.838411789 | infeasible | infeasible |
| 21 | 0.740820874 | infeasible | infeasible |
| 22 | 0.858631313 | infeasible | infeasible |
| 23 | 0.736325876 | infeasible | infeasible |
| 24 | 0.791752281 | infeasible | infeasible |
| 25 | 0.611844528 | infeasible | infeasible |
| 26 | 0.650823084 | infeasible | infeasible |
| 27 | 0.954560346 | optimal | optimal |
| 28 | 0.675534651 | infeasible | infeasible |
| 29 | 0.899912845 | infeasible | infeasible |
| 30 | 0.518105043 | infeasible | infeasible |
| 31 | 0.660857850 | infeasible | infeasible |
| 32 | 0.771930458 | infeasible | infeasible |
| 33 | 0.626888524 | infeasible | infeasible |
| 34 | 0.840603613 | infeasible | infeasible |
| 35 | 0.850607925 | infeasible | infeasible |
| 36 | 0.481032232 | infeasible | infeasible |
| 37 | 0.926112841 | optimal | optimal |
| 38 | 0.766939031 | infeasible | infeasible |
| 39 | 0.895417707 | infeasible | infeasible |
| 40 | 0.667795647 | infeasible | infeasible |
| 41 | 0.647881193 | infeasible | infeasible |
| 42 | 0.859752713 | infeasible | infeasible |
| 43 | 0.618766355 | infeasible | infeasible |
| 44 | 0.470870062 | infeasible | infeasible |
| 45 | 0.455608127 | infeasible | infeasible |
| 46 | 0.834005678 | infeasible | infeasible |
| 47 | 0.720526834 | infeasible | infeasible |
| 48 | 0.897756322 | infeasible | infeasible |
| 49 | 0.888293548 | infeasible | infeasible |
| 50 | 0.763082178 | infeasible | infeasible |
| 51 | 0.595880990 | infeasible | infeasible |
| 52 | 0.686013876 | infeasible | infeasible |
| 53 | 0.712325230 | infeasible | infeasible |
| 54 | 0.628828380 | infeasible | infeasible |
| 55 | 0.876458334 | infeasible | infeasible |
| 56 | 0.766669806 | infeasible | infeasible |
| 57 | 0.778217738 | infeasible | infeasible |
| 58 | 0.861629493 | infeasible | infeasible |
| 59 | 0.853189513 | infeasible | infeasible |
| 60 | 0.827323906 | infeasible | infeasible |
| 61 | 0.834230206 | infeasible | infeasible |
| 62 | 0.726758817 | infeasible | infeasible |
| 63 | 0.843153230 | infeasible | infeasible |
| 64 | 0.927751649 | optimal | optimal |
| 65 | 0.809758758 | infeasible | infeasible |
| 66 | 0.873329681 | infeasible | infeasible |
| 67 | 0.835209853 | infeasible | infeasible |
| 68 | 0.822647967 | infeasible | infeasible |
| 69 | 0.897486083 | infeasible | infeasible |
| 70 | 0.525939335 | infeasible | infeasible |
| 71 | 0.717697946 | infeasible | infeasible |
| 72 | 0.765355134 | infeasible | infeasible |
| 73 | 0.513228357 | infeasible | infeasible |
| 74 | 0.788425630 | infeasible | infeasible |
| 75 | 0.502063377 | infeasible | infeasible |
| 76 | 0.645606727 | infeasible | infeasible |
| 77 | 0.559775641 | infeasible | infeasible |
| 78 | 0.879883766 | infeasible | infeasible |
| 79 | 0.952465226 | optimal | optimal |
| 80 | 0.730619351 | infeasible | infeasible |
| 81 | 0.532134346 | infeasible | infeasible |
| 82 | 0.712713452 | infeasible | infeasible |
| 83 | 0.587189842 | infeasible | infeasible |
| 84 | 0.818891817 | infeasible | infeasible |
| 85 | 0.843487178 | infeasible | infeasible |
| 86 | 0.712940642 | infeasible | infeasible |
| 87 | 0.725945360 | infeasible | infeasible |
| 88 | 0.627496567 | infeasible | infeasible |
| 89 | 0.910501245 | optimal | optimal |
| 90 | 0.623470939 | infeasible | infeasible |
| 91 | 0.607070487 | infeasible | infeasible |
| 92 | 0.782571169 | infeasible | infeasible |
| 93 | 0.667760063 | infeasible | infeasible |
| 94 | 0.811197569 | infeasible | infeasible |
| 95 | 0.886794919 | infeasible | infeasible |
| 96 | 0.820186431 | infeasible | infeasible |
| 97 | 0.804401261 | infeasible | infeasible |
| 98 | 0.927847238 | optimal | optimal |
| 99 | 0.887708453 | infeasible | infeasible |
| 100 | 0.698536427 | infeasible | infeasible |
| 101 | 0.883514648 | infeasible | infeasible |
| 102 | 0.637134206 | infeasible | infeasible |
| 103 | 0.762316260 | infeasible | infeasible |
| 104 | 0.950839374 | optimal | optimal |
| 105 | 0.744731900 | infeasible | infeasible |
| 106 | 0.816726806 | infeasible | infeasible |
| 107 | 0.761377388 | infeasible | infeasible |
| 108 | 0.623011593 | infeasible | infeasible |
| 109 | 0.921603391 | optimal | optimal |
| 110 | 0.802996113 | infeasible | infeasible |
| 111 | 0.864655877 | infeasible | infeasible |
| 112 | 0.913161409 | optimal | optimal |
| 113 | 0.754429535 | infeasible | infeasible |
| 114 | 0.830827813 | infeasible | infeasible |
| 115 | 0.688142983 | infeasible | infeasible |
| 116 | 0.710626540 | infeasible | infeasible |
| 117 | 0.464965603 | infeasible | infeasible |
| 118 | 0.409616647 | infeasible | infeasible |
| 119 | 0.903730797 | optimal | optimal |
| 120 | 0.786552932 | infeasible | infeasible |
| 121 | 0.677663369 | infeasible | infeasible |
| 122 | 0.401489913 | infeasible | infeasible |
| 123 | 0.830523633 | infeasible | infeasible |
| 124 | 0.779522253 | infeasible | infeasible |
| 125 | 0.632027838 | infeasible | infeasible |
| 126 | 0.466773063 | infeasible | infeasible |
| 127 | 0.859848451 | infeasible | infeasible |

## 可行context的两个最优策略

| Context | E策略期望净效用 | E策略CE | E策略质量概率 | CE策略期望净效用 | CE策略CE | CE策略质量概率 |
|---:|---:|---:|---:|---:|---:|---:|
| 15 | 0.368306484 | 0.291009141 | 0.900000000 | 0.368306484 | 0.291009141 | 0.900000000 |
| 27 | 0.485153807 | 0.394641215 | 0.940632994 | 0.485153807 | 0.394641215 | 0.940632994 |
| 37 | 0.343847561 | 0.254554476 | 0.900000000 | 0.343847561 | 0.254554476 | 0.900000000 |
| 64 | 0.289836283 | 0.224048742 | 0.900000000 | 0.289836283 | 0.224048742 | 0.900000000 |
| 79 | 0.501074148 | 0.407887241 | 0.900846397 | 0.500953142 | 0.407911791 | 0.900000000 |
| 89 | 0.237593241 | 0.211897126 | 0.900000000 | 0.237593241 | 0.211897126 | 0.900000000 |
| 98 | 0.358711494 | 0.281607551 | 0.904872233 | 0.358711494 | 0.281607551 | 0.904872233 |
| 104 | 0.548682686 | 0.454099777 | 0.919197526 | 0.548682686 | 0.454099777 | 0.919197526 |
| 109 | 0.409331549 | 0.313578491 | 0.900000000 | 0.409318744 | 0.313809257 | 0.900000000 |
| 112 | 0.381052818 | 0.322154913 | 0.900000000 | 0.381052818 | 0.322154913 | 0.900000000 |
| 119 | 0.252700071 | 0.239445461 | 0.900000000 | 0.252593573 | 0.239777875 | 0.900000000 |

所有可行解最大验证误差：3.553e-15。两个profile的交叉最优性最大违反量：2.776e-16。

## 策略、验证与承诺

CONSTRAINED_RESULTS.json包含完整共享状态catalogue和每个可行解的稀疏policy overrides；未列节点为emit。确定override为动作编号，随机override为按emit/text/audio/image/video排列的五个概率。结合固定context及转移定义，可无需再次求解LP直接执行这个完整反馈控制器。

提取策略经JSON往返后独立向前传播原始hit/erase分支，不复用LP流矩阵；验证质量概率、期望净效用、完整路径指数矩、动作occupation、每条路径预算、终端概率质量和两种费用记账。另检查LP流守恒、非负性、stationarity、对偶符号、互补松弛、primal-dual gap，并用独立无约束Bellman上界及先前reachability结果交叉核对。

**这是初始context的完整policy/precommitment chance constraint。** 路径中某个不利状态的条件失败概率可以高于0.1；不能把初始承诺改说成每一步重新开始都能保证0.9。若中途重新优化，应保持原策略承诺，或显式携带可分配的风险/失败概率预算并证明其递归约束。

不可行context没有通过调低阈值、删除记录或换启发式隐藏。它们在当前预算和模型中连最大达标概率都不足0.9；未知/失败状态若出现也完整保留，不能宣称最优。可行解只证明两个注册profile的有限模型结果，不证明真实媒体质量、一般NDU、物理延迟或全模态模型学习。

实际wall seconds：1.867043；process CPU seconds：1.891499；训练更新：0。结果字节数：135043。

复现：在本目录执行 python constrained_generation.py。旧文件保持不变，重复执行追加attempt。

## 两个profile的实际取舍

主诊断实际完成256个LP：22个数值最优解、234个不可行结果、0个unknown或失败；另外完成三个独立枚举fixture的LP。共享augmented catalogue包含321个状态、837个occupation变量。最大的stationarity残差为3.553e-15，最大primal-dual gap为8.882e-16；独立前向期望收益误差为1.665e-16、完整路径指数矩误差为1.110e-16。质量概率距0.9的最大负向数值误差为1.110e-16，均小于冻结的5e-8验证容差；这些是浮点数值结果，不是区间算术证书。

仅在11个可行context上，expected最优策略的平均期望净效用为0.379662740、平均条件CE为0.308629467；entropic最优策略分别为0.379640894和0.308682897。CE平均提高约0.000053430，期望净效用平均降低约0.000021846，二者平均modeled work均为4.844420276。这里只是在固定可行子集上的描述性取舍，不能把117个不可行context省略后声称系统整体可服务率或整体效用提升。

两种目标在8个可行context上的两个效用指标相同到数值精度，在context 79、109、119呈现不同取舍。因此本例证明了可正确求解两个受约束profile，不支持“引入entropic风险后普遍获得显著改进”。提取的完整反馈策略中，expected有7个context使用一个随机决策节点，entropic有8个；其余可行解为确定性反馈。全部随机化概率已保存在结果文件。
