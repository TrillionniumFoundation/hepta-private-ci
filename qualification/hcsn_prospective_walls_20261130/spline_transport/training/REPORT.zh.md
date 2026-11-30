# 在同一完整自由边界网络中比较缓存和原生输运训练

六次冷进程从相同的每种子初始化出发，在同一真实四分类任务上以 BP 训练两层网络。每臂训练全部172个参数，12个可训练张量全部改变。两种输运实现在三个种子上都得到20/40，即50%的录制分类正确率。它们都只输出跑步或站立，这两类各10/10，羽毛球和步行各0/10。数值接近可以在这个模型上验证；四类强识别能力没有在24次更新内建立。

## 图和输入

使用 #7284 原始壁传播、递归反馈、内生违约壁、权益、双格点复位以及真实 #7500 有限体积单元。两个隐藏层各4个单元和12个空间格，每步0.1秒，按原参数插值两个端点的权益；另一条通道用相同壁及 (K=B(1+1/\gamma)) 的永续美式看跌。两臂都使用这份价格表。下层发往上层的只有原来的对数壁，单元内部按上一拍群体质量、价格和发火反馈演化。顶层对原有四个物理读数产生每拍分数，再平均100拍分数预测活动类别。精确参照使用仓内原生带状 Poisson 数值解；实验臂仅替换有限体积输运及其导数为正的 C¹ B 样条表（格距 .05），不截断时间梯度。每臂优化24次 Adam。数据为六个真实手表轴，官方40段训练录制中按类分32段拟合、8段开发，40段官方留出。三组留出是同一批录制，参与者共4人，不构成120名独立对象。[原图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896a2432ce7170cdd6ee2c39be4b830d3f83ae61/qualification/hcsn-reference/hepta_spiking/network.py) · [数据说明](https://www.timeseriesclassification.com/description.php?Dataset=BasicMotions) · [事前协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cae7d6d4c291f9e3415ff4e1fd5f96ca44b71911/qualification/hcsn_prospective_walls_20261130/spline_transport/training/PROTOCOL.md)

## 首轮真实训练与同权重动力学

| 种子 | 原生→缓存训练秒 | 原生→缓存完整冷进程秒 | 正确数（两臂） | 原生→缓存留出 NLL | 同权最大壁差 | 同权最大发放差 |
|---:|---:|---:|---:|---:|---:|---:|
| 41 | 5.915→4.594 | 9.566→7.951 | 20/40 | 1.181758→1.181941 | .00001034 | .00013710 |
| 83 | 5.759→5.516 | 9.130→8.976 | 20/40 | 1.269119→1.269222 | .00000959 | .00014957 |
| 127 | 5.199→5.231 | 8.062→8.386 | 20/40 | 1.307691→1.307770 | .00000883 | .00015154 |

冷进程包括 Python/Torch 导入、创建模型、编译底层 C、缓存臂的405结点制表、全层 BP、拟合/开发/测试评分、权重及日志写盘和退出。FP64 单 CPU 线程。每次重新建表约23–25毫秒，每表547,560字节。不同的实验环境或同一主机上的负载会改变时钟。

单独锁定每个已训练的原生检查点，在两种输运下逐拍运行同一输入，对两层与全部40段测试录制比较状态。三种子合并的最大活跃质量 (L^1) 差为 .001139，权益价格最大绝对差 .05033，看跌价格最大差 .00666，逐拍类别分数最大差 .000799。输出分类均无改变。首轮六份已存权重冷加载后对全部留出 logits 逐元素完全复现；以 SciPy 从归档 logits 独立重算所有集合 NLL 的最大绝对差为 (4.45\times10^{-16})。本图实际观察到的漂移范围超过 [−6,6]，事前建立的 [−10,10] 表覆盖全部已测输入。先前外给漂移的核级时钟不能代替此处的全训练冷时钟。

## 九对额外独立进程

保留所有模型、超参数和数据，每种子又从零完整训练三对，共18次。所有重训逐字复现原训练的权重张量、24步损失和每个集合的全部 logits。九个新配对中，缓存的训练段和完整冷时钟均为8/9更短。训练段原生/缓存比中位 1.124，范围 [0.922,2.036]；含启动、建表、训练、评分和写盘的完整进程比中位 1.055，范围 [0.921,1.587]。这18次复现针对同一台共享 CPU，9个比值对应重复运行的三个模型，不宜当作独立下游任务上的加速分布。[加测协议](repeats/PROTOCOL.md) · [所有重复计时](repeats/results.json)

## 重放

从本子目录运行。使用 PyTorch 2.6.0+cpu、NumPy、SciPy、threadpoolctl 和 C 编译器。stage.py 从本仓的 Git 对象提取5个原始源码。若本地克隆尚无两条上游记录，可先获取 #7284 的固定提交 896a2432ce7170cdd6ee2c39be4b830d3f83ae61 和 #7512 的 8e5a408b432afbe3ad7b835d36ebf7412d124ea5。数据文件名与 Git blob 见此前的手表报告；从固定的 sktime 目录取两文件即可。

```sh
python stage.py --repo ../../../.. --out stage
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run.py --stage stage --train BasicMotions_TRAIN.ts --test BasicMotions_TEST.ts --out out
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python verify.py --stage stage --train BasicMotions_TRAIN.ts --test BasicMotions_TEST.ts --out out
```

若仓库 Git 根与上述相对位置不同，将 --repo 直接设为本仓 Git 工作区或裸仓库路径。full-evidence.zip（SHA-256 f26fd045890915579a6a45e395cd8cc053dc71dfff5c66c50f9369d5f738bd5a）保留原生六个 .pt 检查点、完整更新历史和逐样本分数，可直接解包后运行验证。[固定数据](https://github.com/sktime/sktime/tree/b2024a4fe2af3a48d784d4fa8d00f48952ec51e0/sktime/datasets/data/BasicMotions) · [全部检查点与逐例证据](full-evidence.zip) · [独立加载和评分](verification.json)
