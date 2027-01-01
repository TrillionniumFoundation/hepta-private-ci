# 原生仿射权重构造：固定 512 行 F64 对照完成

唯一预注册事件完成，全部10个机械与数值门通过。**8个无限NLL被消除；512行的分类预测一个也没有改变。** 已曝光480仍只有115个正确，低于原先验的193个。本事件证明的是概率支持的有限修复，没有证明分类、ACT、交易价值或NDU提升。

没有新模型、encoder、原神经尾部、Actor、DP、fit或native执行。实际新增的是512次7×7独立读出应用。之前的原生标量资格只消费其保存返回值；原552尾部FAILED和所有既有UNKNOWN保持原状态。

## 1. 质量：修复了什么，仍然没有修复什么

以下是同一原ROG stable profile下的F64 published语义。旧T和prior仅消费之前保存输出，没有重跑。所有数据均已曝光。

### 训练32行

| 读出 | 正确数 | mean Brier | mean NLL |
|---|---:|---:|---:|
| 原先验控制（保存） | 9/32 | 0.7950361604207759 | 1.6838880218104881 |
| 原T（保存） | 13/32 | 0.7361006345067836 | 1.4953968137850677 |
| 新仿射S | 13/32 | 0.7361006726194724 | 1.4953970427956305 |

训练Brier和NLL略有变差，不掩盖这一点。

### 已曝光480行

| 读出 | 正确数 | mean Brier | mean NLL | 无限NLL行 |
|---|---:|---:|---:|---:|
| 原先验控制（保存） | 193/480 | 0.7951429980276135 | 1.7039796320806793 | 0 |
| 原T（保存） | 115/480 | 0.8001775889481559 | +∞ | 8 |
| 新仿射S | 115/480 | 0.8001775724734876 | 1.8820186537201193 | 0 |

新S相对T的480 Brier只降低约1.65×10^-8，且仍差于先验；其有限NLL也仍差于先验。这不能包装成整体模型变好。480不是fresh test，训练32亦不是独立验证。

全512仍128个正确。旧/new published预测差异0，新published/新ideal预测差异0。原8个无限NLL全局行号为358、359、360、361、362、363、434、511，均为真实类0，仍全部分类错误。其新NLL均显示为15.942385152878742，与理想23 log(2)对应。完整逐行原字和误差保存，没有只保留汇总。

## 2. 实际参数构造与数学限制

令M=2^23。原T每个实际F32存储数为m/M，列整数和M。新矩阵为

\[
S=(1-7/M)T+(1/M)\mathbf1\mathbf1^\top,
\quad S_{ij}=\frac{M+(M-7)m_{ij}}{M^2}.
\]

程序读取此前HIA measurements中后49个实际candidate-native返回整数，核Core/object/ELF/build/verification/evaluation/workload身份及全部62例记录，再组装F64。未再调用HIA、VM、native或证明器。参数随后写盘、fsync、读回：49个F64 word逐一用Fraction验证等于实际整数除以2^46；Safetensors的payload与raw words完全相等。

新工件：

- raw F64 words：392 B，SHA a83612064e832c56e349b5d54a8f7688900bf5ea9ff02a821e307641842b1207。
- Safetensors：616 B，SHA 0b6a9f6723f1e1743d522d528cf6db6088a4eb310ccee69471ad70f9e47704d4。
- tensor price_readout.matrix，F64，[7,7]，只标记研究用途；原F32 parent未改。

每项S均可由F64精确表示，正列和严格为1；非负列的任意部分和也可精确表示，所以这里普通F64列加法恰为字级1。然而实际乘法、dot和输出归一化仍有舍入，不能把矩阵性质外推为所有输出字和为1。

对理想P*，SP*=αTP*+ε1，α>0，因此所有类别顺序和平局对全部输入保持。这预先限制了修复能力：它可以补全概率支持，却不能提高理想argmax准确率。原class0零行是实际字节证据；新class0行为ε。没有把“训练没有class0”本身当成必然零行定理。

S是一个新的F64读出表示。它不是原F32网格中的同预算参数，也不是321M模型原W1/W3的LoRA编辑；完整原生标量证明不自动变成整个模型的质量证明。

## 3. 浮点与精确值的实际对照

沿原来源，先把每行原F32概率精确归一化为P*，再逐分量转成P_f64。新S每个dot是7个显式标量乘积后math.fsum；7类再共用一个math.fsum分母做F64归一化。profile()与normalize_input()的AST已独立核对，和原科学源一致。

旧exact q没有重新做矩阵乘法；新exact q通过冻结旧exact q的精确仿射式得到。来源依赖明确保留。每行Brier保存为完整Fraction；分组显示值使用逐行转F64、fsum、除行数，未声称512行的大分母均值被精确聚合。NLL是该数值profile下的math.log，不是精确超越函数结果。

全部512行观测到：

- F64线性及published输出到新ideal的最大分量误差均为103749967/1487908549327494615924736，约6.97×10^-17。
- 线性总质量最大精确误差为77/576460752303423488。
- published总质量最大精确误差为4718593/37778931862957161709568。
- 最小published概率为1.1920928955078122×10^-7，超过冻结的2^-32下界。
- ideal无最大值平局，最小严格top gap约1.31×10^-5；这只是本批保存行的数值。
- 所有固定质量/身份/数值门通过，没有改epsilon、容差、精度或求和顺序。

class0的published概率在个别行与理想ε有末位差异，原字全部保留。此次“512行相同预测”是实际有限对照，不能变成所有输入的F64 argmax等价定理。

## 4. 唯一执行、原环境路由与真实成本

- HeptaRuntime host：ROG。
- 唯一key：wsp0b80-affine-saved512-scientific-v1。
- 原job：1a29b51730c-d253-6f07，reused=false。
- H durable exit0，output_complete/durable均true，stderr0。
- 源：32609 B，SHA067ec6ecb03f21c07d7dba3800281c3fc0172d558f7c20fea891fcf3b686d121。
- 原draft保持74c5254f…；只改status后的协议为16038 B、SHAc57047144a59e7ee84420e42807b58c0ef2a59f2763de48b38495ff1c1f94afe。
- 实际请求SHA233c6fbd86efde568cb170120813fbf4cc12be14e675324d13004922fb4cee7a。
- 进程CPU快照0.192058483秒；guard之后CPU0.181332357秒；guard wall0.260104883秒；maxRSS31660KiB。
- 实际输出317878 B（14文件含manifest），manifest SHA56007b4cc268bcb3ed51d08e9103cbaac25aaca62e862d5ef5c6497b48f38955。

| 主要固定操作 | 实际次数 |
|---|---:|
| 核对保存native/VM工作负载记录 | 62例 |
| 消费原native矩阵返回整数 | 49 |
| 新F64参数字读回 | 49 |
| 新七分类矩阵应用 | 512 |
| 新7项F64 dot | 3584 |
| dot乘积项 | 25088 |
| 新输出归一化除法 | 3584 |
| 新exact仿射分量 | 3584 |
| 旧矩阵应用/新exact矩阵dot | 0/0 |
| 新模型、encoder、fit、DP、native | 0 |

所有计数、phase和原始终态保留。CPU数字不包含前置推导、HIA资格、源码审阅、H调度、数据恢复或归档；不能作为全研究成本或NDU净收益。未完整定价的成本继续unknown，未改为零。

10CPU/20guard/30supervisor/256MiB/2MiB/NOFILE64/nice15/单CPU合同未扩大。新程序在写前预留逻辑输出字节；文件系统块/inode与H日志另计，不能称已预留实际磁盘配额。

路由继续使用原ROG stable profile9a53c44c…：CPython3.14.4、17个映像共25419076 B、CPU0和完整原环境。通用Colab/Kaggle即使同为F64，也不自动是相同生产者；换环境会新增混杂。该选择针对这个小型保存输入比较，不声称云不可用，也不改变后续合适大型计算优先Colab/Kaggle的要求。旧UNKNOWN与552 FAILED均没有被此成功关闭。

## 5. 保存、独立字节核验与限制

完整ROG事件以66逻辑文件封存，远端ZIP SHA5d2be3ac…；通过11个固定版本分块回收，所有65个原manifest文件逐字核验。独立保存字节检查再次绑定49个F64参数到实际native返回，核34输入与全部13原输出、512预测和8个原零目标概率。该检查只读取原字，不重算NLL/Brier、不应用任何矩阵或模型。

完整交付包含34个实际输入、原始新参数与全部输出、源码/冻结前draft/正式协议、批准与独立审阅、route、真实请求与H终态、恢复与只读核验材料。执行前的数学稿、route和draft原字保持其当时状态；本README是执行后的说明。

所有生产门均关闭。本次未测ACT40、真实resident接线、未来窗口、调用成本或交易收益，也没有给S新的FW最优界。原来优化T后的历史失败保持，新增S只把一个可精确定义的输出支持缺陷修复到实际存储字节与本批F64应用层面。

## 相关原始来源

- [原单纯形训练目标与负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ad6b35cfcd21355f8b696d44a10ab39784d88cc/research/hepta-wsp-pocket-simplex-readout-20261221-0b80-r1)。
- [此前原生仿射标量资格与完整成本边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/95db28a351a65fe6b274d38c3eac8ad2213c71f8/research/hepta-wsp-uniform-affine-native-qualification-20261221-0b80-r1)。
- 本事件的事实直接由event/output/RESULT.json、event/output/ROW_METRICS.jsonl.gz、原F64字、OUTPUT_MANIFEST以及ledger中的原toolresult支持；完整输入在Library包，Git保留明确依赖。

