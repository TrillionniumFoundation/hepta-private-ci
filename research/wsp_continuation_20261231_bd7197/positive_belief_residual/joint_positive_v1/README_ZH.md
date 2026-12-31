# 旧24可改与非负 posterior 读出：实际 F32 资格完成

两份唯一候选均通过旧 TRAIN 的全部354约束、原μ、原 guard 实际 F64 读出包络及预算4。这里只认证存储字段与原训练合同；新样本质量属于单独事前冻结单元。

| 表示 | LP次数 | 实际F32预算上界 | 最小原guard excess下界 | 原约束/包络 | 旧24改动/q非零对 |
|---|---:|---:|---:|---|---|
| HCSN | 1 | 0.5665910205558266 | 1.000027563324433e-5 | 354/354，全过 | 5坐标/5对 |
| EWMA | 1 | 0.5642674937781871 | 1.0000217666371625e-5 | 354/354，全过 | 5坐标/6对 |

数组为C-order little-endian F32 2×48、384 B。HCSN SHA：3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff；EWMA SHA：8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e。FIELDS.npz保留原parent与实际candidate。

## 保持的合同

在先前精确排除“旧24固定+非负q12、预算4”后，本单元只释放旧24的反对称读出增量。score=row1-row0；δ=u−v为row0方向，LP块为[-sH,+sH,s(q+−q−)]。60变量、原354行/符号/μ/RMS、1.1求解缓冲、10秒highs-ds均固定，保留24220104/24220105两条旧错误符号保护。

写入row0=F32(parent0+δ/2)、row1=F32(parent1−δ/2)，q为±F32(a/2)。准入用原μ，预算从全部真实F32字逐项Fraction计算。原guard字节及materialize/additional_stored_check函数AST均未改。

## 权重改动语义

HCSN旧坐标变化为u0、u3、u0³、u0²u3、u0u3²：u0是末端真实零query后的fast boundary通道差，u3是slow ready通道差。EWMA变化为u0、u3、u0³、u0u2²、u0u3²；这里的u是固定EWMA标量，不能称神经boundary/ready。各改5坐标、10个F32字。本次改变读出权重，未改变内部状态、First-Passage/Reset算子或解析推进电路。

HCSN非零q对应(p,h)=(.6,0),(.75,.02),(.75,.1),(.9,.02),(.9,.3)；EWMA另含(.9,.1)。系数非负但和未约束为1，不是凸概率混合。精确分数、原始坐标系数和实际预算分解见recovery_v1/STORED_WEIGHT_SEMANTICS.json。

## 原失败和明确续接

原源码在11:16:24 UTC冻结。11:19:44的ROG进程完成并保存HCSN唯一LP解后，以OpenBLAS分配错误退出1；没有candidate/guard，EWMA尚未开始。原记录和stderr完整封存，不把外部监督器exit0称作科学成功。失败位置的控制流证据是保存raw解后下一BLAS操作为诊断A@values；未捕获原失败瞬间的虚拟地址峰值。

root随后明确授权保存解续接。11:36:44冻结新源码、失败SHA和输入pins；11:37:21执行独立冷消费者与剩余EWMA求解。消费者不导入SciPy/HiGHS，仍用原NumPy guard及enclosed检查。HCSN重解0次，EWMA补1次；三个子进程exit0。原1CPU/1GiB限制没有增大，原失败+续接科学子进程合计2.022359266964486秒。两candidate在原guard前写盘，并于11:39:39封存。HCSN实际字节与先行独立stdlib预检完全一致。

## 独审和调用账

INDEPENDENT_RECOVERY_REVIEW.json（SHA b69151163ae7531edb8fdf2f74efb8fb3dc9b0afad01fe81a290b4e54aa2d504）从原3个ZIP重建H/E各354条矩阵、原μ/RMS/parent，逐F64字核LP数组，逐96个F32字核写回，重算Fraction包络、两行预算和q子空间。独审0新LP、0核心状态、0原guard重调用。

本family总2LP（原H1+续接E1），此前独立primal/dual共4LP，因此本任务链合计6LP；不含另一条上游UNKNOWN作业，后者计数保持null。正式guard共2次、708条读出评价；核心forward/新状态/新seed/BP/梯度/R4读取均0。独立H预检另外生成1份期望字节，不计新优化候选。两份实际字段是原两个冻结求解的确定性写回。

## 出处、路由与交付

正常Colab plan以379367 B源被COLAB_SOURCE_LIMIT_EXCEEDED拒绝，同一自身request inspect为REQUEST_NOT_FOUND，没有云科学派发或owner复用；之后在授权的受限ROG回退。未触碰另一上游UNKNOWN、Pocket4、交易权重或服务。旧原件与明确续接使用不同目录，所有失败保留。

Git导出保存协议、冻结源码、求解结果、实际字段、精确认证与白名单收据。原始输入已有主线归档，Git不重复复制；INPUT_SOURCE_INDEX.json给出commit/URL/SHA。完整证据ZIP另含原3ZIP、7个原成员与云payload。原始runtime私有回执只留ROG，公开收据使用字段白名单，记录投影与被省略原件SHA。EXPORT_MANIFEST.json明确哪些是冻结原字节、哪些是导出生成文件；不改科学原件身份。

本结果只关闭这一个更大候选族在旧训练约束内的可达性缺口。此前固定旧24族的Farkas不可行证书仍有效；新候选尚须独立新seed检验，不能由训练资格推出广泛泛化、NDU全局最优、金融收益或生产采用。
