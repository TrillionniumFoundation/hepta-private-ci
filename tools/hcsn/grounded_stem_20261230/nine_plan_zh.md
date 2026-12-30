# 跨来源数字图像到离线按钮选择的预案

目标是在不替换原视觉细胞的条件下，减少数字 9 错读为 3 或 5 的次数。UCI 80 的 1,797 张原测试图已看过汇总结果，全部降为开发证据。唯一的迁移检验取 [MNIST](https://github.com/cvdfoundation/mnist) 官方测试集全量 10,000 张，原作者为 Yann LeCun、Corinna Cortes 和 Christopher J.C. Burges。仓库[较早的另一条路线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fad954b410ee4e7e320c9e6880d1243e584e5a3a/tools/hcsn/programmed_stem_20261230/mnist_replay/README_ZH.md)已用过 MNIST。当前光学模型及本补丁没有基于该组图片或标签选择权重。此次在冻结后才取图，预测封存后才取标签。不可据此宣称仓库从未见过 MNIST。训练数据、样本原型、梯度和 GPU 一律不用。

## 输入与预处理

镜像为 [CVDF](https://storage.googleapis.com/cvdf-datasets/mnist/t10k-images-idx3-ubyte.gz)，同字节的 [OSSci](https://ossci-datasets.s3.amazonaws.com/mnist/t10k-images-idx3-ubyte.gz) 备选。文件长度和 SHA256 依据 [TensorFlow Datasets 校验表](https://github.com/tensorflow/datasets/blob/master/tensorflow_datasets/url_checksums/mnist.txt)，Git blob 为 `01078e16a322137f36305d08c539da495f58ac15`。解压前检查文件，解压后检查大端 IDX 头和长度。图像文件 `t10k-images-idx3-ubyte.gz` 共 1,648,877 字节，标签文件 `t10k-labels-idx1-ubyte.gz` 共 4,542 字节，摘要见 [评测脚本](nine_eval.py)。不保存或发布任何原图和逐条预测到版本库。

MNIST 的 28×28 无符号单字节按行读取，向右为 x 正向，向下为 y 正向，墨色 255、背景 0。无反色、镜像、旋转、转置、矫斜或寻找最佳位置。取灰度至少 32 的外接矩形，两边较长者为边长 S，按矩形几何中心取得正方形。保留方内所有灰度，画布之外补零。每个源像素边长计 16 单位，输出每格边长为 2S。在两轴按实际重叠长度计算格内面积平均，乘 16/255 后按半数向上取整，得到 0 至 16 墨量。无前景输出零图。UCI 直接用原生 8×8 墨量。之后两组共同使用原版有限重心调整和同一冻结模型，批次之间不交换数据。

## 受限修正

[控制点](nine_weights.json) 增写八种上方带环、下方弯尾的 9。沿用原版 48 种宽度、剪切和笔宽变体。类内去重。对原判为 3 或 5 的样本，用旧静态四项距离比较原类别最佳图样 d 和新增图样最佳距离 g。四项为墨量、轮廓、形状和对称倒角，量化后分别乘 5、4、2、1，同一图样共用四项。新增图样不进入原库，不改原分类器、序列时钟和其他读出。

对原始 8×8 墨量逐个阈值 t 从 1 至 16 取前景 x ≥ t，背景从边缘做四邻域扩展。每格累计未连到边缘的背景次数。上部内区（行 1–3、列 1–6，零起算）最大次数为 u，下部内区（行 4–6、列 1–6）为 l。主修正仅当 l ≤ 1 且 100g < (81 + 10 min(u,6))d 时改判 9。无上环时要求新增几何距离减少超过 19%，上环证据每多一级放宽 10 个百分点。严格小于避免等号时修改。以上为手写先验，未搜索阈值。

主方法、去 θ、静态四项、原谨慎模式各比较五个版本。原判、只看 g < d 的几何改判、主修正、主修正触发时一律拒答，以及选择性修正（触发后仅 u ≥ 4 且 g < d 时改判，其余触发改为拒答）。原拒答不能转为接受。每批记录受影响位置与原值，在内存逐个检验恢复原判；关闭补丁直接调用原读出。设修改集合为 E，主修正净增正确数严格等于 E 中真 9 的个数减去 E 中原判正确的 3 或 5 个数。其余变化只能是错改错。这个性质约束修改范围，无法保证泛化受益。

主比较预先指定为 MNIST 上 scan_theta.patch 与 scan_theta.base，须同时提高全样本正确数和 9 的召回率才判定本轮提升。拒答计入全量分母。各分支保留原始错误、拒答数、9 的精确率与召回、配对增损、错改错和完整混淆矩阵。去 θ、静态、几何等属对照，不以其中事后最高者替换主方法。

## 离线动作验证

用原 organ.point 调用由 0.1B 干细胞提取的单事件 ACT 及 HIA 选择器。十个合法数字控件按正逆序各十种循环移位，共二十个布局。每个布局穷举 −1 至 9 的提议，缓存返回索引所对应的按钮标题。第 i 张图取布局 i mod 20，不按标签分配。分别与逻辑上按数字直接选择的动作逐项比对。另测缺一项和重复标题的布局各 200 次，要求拒绝。传入的是已知控件及标题，未定位像素控件、未操作设备。动作器的提议来自视觉读出，不能独立验证该读出。即使动作映射全对也会执行视觉误判。

## 复核

在仓库根目录令 D 指向 tools/hcsn/grounded_stem_20261230，VM 指向旧光学协议钉住的 HIA v9 根，DATA 指向私有数据目录。保存私有预测后记录打印的封存号，标签另取，评分时替换 SEAL。开发复现将 mnist 改为 uci，目录只需放 optdigits.tes。两组使用不同私有文件名。

```sh
export PYTHONPATH="$PWD:$D:$VM" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B "$D/test_nine.py" -v
python3 -B "$D/nine_eval.py" predict mnist "$DATA" "$DATA/private.json"
python3 -B "$D/nine_eval.py" score mnist "$DATA" "$DATA/private.json" --seal "$SEAL"
```

合成单测含一个边缘反例。全黑底上中央 8×8 方块全亮，左上角单像素灰度从 31 升至 32 时，外接边长由 8 跳到 18，输出墨量总和会减少 750 以上。外接框这一步不具有任意小噪声下的稳定性。测试限正向孤立单字，不推断任意截图可用。
