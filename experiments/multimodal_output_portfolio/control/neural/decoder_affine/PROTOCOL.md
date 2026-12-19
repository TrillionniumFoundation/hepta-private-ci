# Decoder末层直接修复诊断：冻结执行协议

既有干预的负结果：全部21路径、12权重、两个context及IID/OOD中，all4correct与all4agree均处于0。重建proxy改善不足以说明联合语义完成。本诊断检查固定features中是否仍有可由末层affine读出的信号；一个线性块的解不等于全模型免训练或全局NDU解。

## 固定对象

保持12份generator+residual的encoder、核心、第一层decoder、refiner与状态转移。仅修改四个24→D_m末层affine，共5200个参数。原head配对保留；推理图形状与Linear MAC不变。质量函数变化后不复用旧critic来声称动态控制最优。

使用全新数据：train4096/970101、selection1024/970202、test1024/970303、OOD1024/970404。原封存集810404/810505及v2测试920505/920606不进入训练或选择。单一方法与超参，预先固定后完整报告全部test/OOD，无test择优。

## 直接解的准确子问题

训练均匀使用21条长度0至2的路径。固定feature是第一层decoder的tanh输出Φ∈R^24。预激活目标转换固定为：text逐token取log(0.9×onehot+0.1/8)；audio取atanh(clip(y,−1+10⁻⁴,1−10⁻⁴))；image/video取logit(clip(y,10⁻⁴,1−10⁻⁴))。

原参数W₀,b₀下令R=T−ΦW₀−b₀，每个head解
\[
\min_{\Delta W,\Delta b}N^{-1}\|\Phi\Delta W+\mathbf1\Delta b-R\|_F^2
+10^{-3}\|\Delta W\|_F^2.
\]
bias不惩罚，训练内中心化，CPU float64 Cholesky解24维系统，最终float32。保留均值、Gram、cross-moment、旧/新参数、正常方程残差。这只解给定feature的变换目标ridge，不能推断原CE/MSE或NDU最优。

## 评价和费用

全部21路径保存原/新head的U、四loss和冻结64模板因素ID。主要报告STOP与同一旧固定路径的配对变化；另在selection上分别为两套head各选一条最强固定路径，再比较test/OOD，避免只给候选重新选择的机会。

保留原U=.55mean(exp(−loss))+.45prod(exp(−loss))，同时报告各模态因素准确率、all4correct、all4agree和loss。只报告合成模板下的语义代理，不能称为自然媒体人评。共同错误不计作共同正确。

正向、标签、feature提取、矩阵构造/求解、评价分开记账。Torch Linear hooks与CPU稠密收缩分别核验；exp/log/tanh、复制和总时间另行说明。参数变更范围及冻结张量前后哈希检查。推理MAC没有增加也不等于墙钟不变。负结果全部保留。

训练inputs/targets、源码、固定weights和充分统计量保留以允许重建；若没有独立重新生成全部训练features，须明确审计仅核验统计量到新参数的代数关系，不能声称已独立重跑整个训练前向。

## 判别范围与执行状态

持出joint正确率提升表明这些固定features至少含有可被该读出器利用的信号。失败只说明该固定24维feature、目标变换和ridge方法不足，不证明encoder没有信息或所有非线性decoder都无效。

本协议、runner与streaming_ridge.py必须在执行前统一冻结。既有试验保持原样，负结果不变。

## 实现约定与可复核证据

N=4096×21=86016 是每个head的路径×请求行数。Phi不标准化，
仅训练内中心化；lambda=.001没有验证集网格。原W0是权重正则的中心，
bias无惩罚。记 Cxx、CxT 为训练中心矩，则
(Cxx+lambda I)DeltaW=CxT−Cxx W0，
Wnew=W0+DeltaW，bnew=muT−muX Wnew。
这与上文residual ridge严格相同，原b0因为新bias无惩罚而抵消。

按256请求一批流式处理21路径，绝不把21份高维targets常驻内存。
目标T对同一请求的路径不变，因此
sum_path Phi_path^T T=(sum_path Phi_path)^T T。
每批保留sumX、sumT、sumXX、sumXT、sum(target²)、总样本数，
中心矩与正常方程用CPU float64计算；显式Cholesky及两次三角回代。
保存充分统计量、Cholesky、完整DeltaW、float64解、部署float32参数和正常方程残差。
三种训练内目标值均保留：原参数、float64解、实际float32参数。
只能说该变换目标二次问题得到直接解，不能说原CE/MSE/NDU被直接全局优化。

所有12模型完成直接拟合后才运行新selection。双方各自按
mean(U)-kappa×(10368+路径动作MAC) 从全部21路径选强fixed，固定PATHS顺序，
STOP优先打平。随后冻结全部选择，再生成test和OOD并完整评价，不设通过才开放的门，
无test择优、不用joint-correctness另选路径。统计报告必须保留每seed和arm；
请求在模型间共享，训练seed只有3，不能把12模型行当12个独立seed。

固定使用原eager计算图。每个head仅替换末层weight/bias，允许范围恰为5200参数，
其余模型参数和所有buffer在旧/新模型间逐一保持同hash。旧模型完整hash不变，
新模型完整hash及改动参数数目保留。推理图及每条固定路径Linear MAC不变；
路径重选可能改变总动作成本，单列公平选择对比。无critic参与本诊断。

## 完整输出重建与空间约束

每个评价split保存原/新21路径的U、4损失、4模态factor argmin、
all4correct、all4agree和各模态correct。目标因子与64个固定模板一致。
all4agree允许共同错误，绝不代替all4correct。

另外保存所有请求的node_z[N,21,12]：空路径保存共同初始z；
非空路径p保存此次最后动作p[-1]更新后的z。对任一终路径p与模态m，
其最终z为最近一次动作m所在前缀的node_z，若没有则取根。
逐节点断言未更新分支等于父节点，且根四分支相同；旧/新节点必须逐值相等。
因此这21个节点足以恢复所有21×4终分支，再用所保存的四head首层和原/新末层
参数重算全部完整输出、损失和64模板分类，无须重复存储208维输出。
若节点不等，保存双方节点并明确失败，不能丢弃差异。

训练原始inputs/targets和新selection/test/OOD原始数据各保存一份，
充分统计量与head权重每模型保存一份。训练feature按固定batch/path顺序增量hash，
不保留21份展开targets。独立审计如果只从统计量复算直接解，
必须明确尚未独立重新生成全部训练features。

## 费用、运行边界及失败

仅实际torch.nn.Linear forward进入神经MAC账。训练每批原21路径树每请求90048 MAC，
提取所有路径/四head首层feature每请求24192 MAC（四次批量Linear调用）。
将21路径目标重复利用后，CPU Gram为N×24²/每head，
cross-moment为4096×24×D/每head，另计目标norm点积、中心残差RHS、
Cholesky、回代、bias恢复、正常方程核验和三次目标值诊断的稠密收缩。
sum/outer-product、log/logit/atanh、点级非线性、模板距离、copy和内存不冒称免费；
源报告其范围、规模和独立时间，不混入Linear MAC或声称实际吞吐提速。

全部原/新评价树均独立执行并实测Linear hooks，期望每请求每模型90048 MAC、
每棵树198次Linear调用。所有原/新固定路径单次成本由相同已审计图得到。
语义模板距离计算单列坐标比较规模，不能隐瞒为无计算开销。

CUDA必需，TF32禁用，确定性算法打开，梯度全局关闭。源合作时间上限480秒T4，
检查点位于模型、训练batch和评价阶段之间，外部setup/transport独立。
任何hash、参数范围、正常方程或真实账本错误保留partial并标记incomplete；
任何数值/语义负结果仍照实保存。无自动改lambda、改split、重启选优或新训练。
