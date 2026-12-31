# 新全域 rank2 proxy 候选：实际 F32 严格验收与精确范数

## 已完成的结果

唯一一次只读严格验收通过。实际封存 F32 candidate 的六组目标概率下界均
大于 0.9，六组均满足严格 argmax；选定行的存储实数 preactivation 满足
5.5 admission floor。完整十字段绑定、新 u 的 head 公式、原输入和所有
源文件身份均通过。没有修改候选，没有追加优化或候选重试。

新候选的联合 physical 更新范数严格位于

\[
[47.097228480800077784,\ 47.097228480800077785].
\]

相对于原 joint candidate，联合范数严格减少

\[
[2.175843737361455350,\ 2.175843737361455352],
\]

即减少
`[4.415888109691407404%, 4.415888109691407409%]`。
这是实际 F32 存储字段的可证范数改善。body 的更新增大，head 的更新减小；
不能写成两者都改善，也不能据此宣称全体 F32 权重的全局最优性。

## 1. 独立验收与完整身份链

上游 trial 的唯一 candidate SHA256 为
`579ea3716bd21974a1d8eda2fe368993b689ffb63ba7f76bf966ed35a75c8a13`。
本审计先固定新 adapter、协议及 14 项合成控制，全部通过后才解码真实数组。
独立 freeze SHA256 为
`a982c6b42596db81f004e5be633d1ff3f4503be83dfbfadb10f79125ab6d9585`。
复用的 strict core、rational GELU、负指数界、exact norm helper 与此前
资格化版本保持原字节，核心 11 项与支持绑定 9 项资格也核对其源 SHA。

实际解码三份 NPZ：原 input、原 joint candidate、新 optimized candidate。
原 analytic、固定系数 archive、solver witness 和两个 packet 只核对文件
身份；本次没有再次进行 coefficient extraction、全域 solve、body 物化
或 packet decode。上游的一个候选、一次全域优化、六组 F64 diagnostics
与三个 receiver 作为已发生的独立证据引用。

共核对 90 项 binding keys，对应 88 个不同 pathname。两对 alias 分别是
原 input manifest、原 protocol 与它们在原 source manifest 中的同一路径。
全部绑定文件在本次计算前后 SHA 一致。不能称为“90 个不同文件”。

## 2. 新 head 确实对应新 u

候选实际存储值为

\[
u=0.02214299653798212,\qquad
\operatorname{F64}(1/u)=45.16100602213839.
\]

独立 adapter 没有调用上游 head 生成器，也没有使用旧 joint head 作为
答案。它从原 F32 base head 和原 input 的 cached F64 physical w 出发，
在 FE_TONEAREST 下依次进行 reciprocal、减一、每行 multiply、每行 add，
最后一次 F32 rounding。全部 764 个选定 head 字节与候选一致，前四项
保持原字节；right 第一列也逐位对应原 cached w。

这个复核实际执行 1 次 reciprocal、1 次减法、764 次乘法、764 次加法、
764 次 F32 rounding，另行记录 attempted/completed。它不是零计算。
cached F64 w 只用于构造公式绑定；下述 scorer 的 physical head 始终
按精确存储值 `base32 + B3_32 * A3_32` 计算。

其余八个参数字段均保持原字节，body 前四行保持原字节。相对于原始参数，
body 改变 586752 个 F32 words，head 改变 764 个；相对于旧 joint candidate，
body 改变 586751 个 words，head 改变 764 个。所有辅助数组和完整十字段
的 dtype、shape、array SHA 与 manifest/parent_id 相符。

## 3. 六组严格概率与 preactivation

审计以原 captured F32 H1 为输入。F32→F64 promotion 经位模式证明；
选定行每个 dot 执行 768 项显式、独立的 F64 multiply/add，并应用 gamma768
误差界。四个未选行包含原 body LoRA，使用精确有理算术与 rational GELU。
完整 signed physical head 和七个 logits 的 softmax 均以有理区间传播。

| Group | 目标概率下界 | 目标概率上界 | 下界 >=0.9 | 严格 argmax |
|---|---:|---:|:---:|:---:|
| 0 | 0.900985694445867215 | 0.901014114317733722 | 是 | 是 |
| 1 | 0.900985722437393511 | 0.901014142302108353 | 是 | 是 |
| 2 | 0.900985792735347674 | 0.901014212582101815 | 是 | 是 |
| 3 | 0.900985781655727306 | 0.901014201505312223 | 是 | 是 |
| 4 | 0.900985663305421587 | 0.901014083185244288 | 是 | 是 |
| 5 | 0.900985592590726185 | 0.901014012488616056 | 是 | 是 |

最小概率下界是 `0.900985592590726185`，不是原 F64 diagnostics 的概率。
各区间为 outward decimal 包络；真实概率排名不能仅用各方法的下界排名。
本次与旧实验的区间重叠，因此没有宣称真实概率优于旧候选。

所有选定 preactivation 的最小值严格位于

\[
[5.999999872741786828,\ 5.999999873091143559].
\]

统一线性误差上界位于
`[0.000000000174678364, 0.000000000174678365]`。
5.5 admission 条件通过，但 min(z) 的整个区间仍低于 6。原设计 floor 6
的失败记录保持不变；此结果也不能改写成实际 F32 图通过了 floor 6。

## 4. 实际 physical 范数与 proxy 的区别

以下都是实际存储字段的精确平方和经有理平方根界导出的 outward 区间。
固定 LoRA 在更新差中抵消；原 physical norm 的归一化分母仍包含精确 LoRA。

| 更新部分 | 原 joint candidate 范数区间 | 新 optimized candidate 范数区间 |
|---|---|---|
| Body | [41.204039722425313872, 41.204039722425313873] | [43.358112712540615700, 43.358112712540615701] |
| Head | [27.019673505965218650, 27.019673505965218651] | [18.390839909566660544, 18.390839909566660545] |
| Joint | [49.273072218161533135, 49.273072218161533136] | [47.097228480800077784, 47.097228480800077785] |

相对原 joint，body 范数增加约 5.2278199%，head 范数减少约 31.9353733%，
joint 范数减少约 4.4158881%。相对于上一轮固定 u 的 rank2 candidate，
joint 范数减少区间为
`[2.175843782432243370, 2.175843782432243372]`，
百分比为 `[4.415888197123569581%, 4.415888197123569586%]`。
上述差值从两次严格 outward 区间作有理区间运算，绑定了旧结果的精确 SHA。

实际 F32 更新的 joint squared norm 位于

\[
[2218.148930572686002844,\ 2218.148930572686002845].
\]

上游 ideal proxy 的全域最小值包络为
`[2218.148932232993647833, 2218.148932232993647834]`。
proxy 值减去实际 F32 squared norm 的严格区间为
`[0.000001660307644988, 0.000001660307644989]`。

这两个对象不同：proxy 使用固定 F64 系数的精确有理族，实际字段还经历
u、因子、head 与 F32 存储的舍入。舍入后的字段可离开原 proxy 族，所以
其实际代价略低于 proxy 下界并不推翻那个族的证明；同样不能把 proxy
全域最优性移植给 F32 字段。严格验收解决的是这一个实际候选的可行性和
范数，不是整个 F32 搜索空间的最优性。

## 5. 实际工作与成本

本次严格图确实完成六组，计数如下：

| 工作 | 实际数量 |
|---|---:|
| 选定行 F64 products | 24643584 |
| 选定行 F64 additions | 24643584 |
| 选定 activation 单边尾界 | 32088 |
| 未选行 exact base products | 129024 |
| exact A1 projection products | 64512 |
| exact B1 combination products | 336 |
| 未选行 rational GELU | 168 |
| selected exact head products | 32088 |
| unselected head interval products | 168 |
| 负指数 endpoint 求值 | 84 |
| completed interval graph groups | 6 |

新 head 独立复核的算术见第 2 节；exact physical norm 审计 attempted=1、
completed=1。native forwards、新优化、新候选、full F64 reference 和
packet decode 在这个审计阶段均为 0，不能由此说成没有模型相关计算。

完整 audit child 的 wall 为 `11.941321354000138 s`，CPU 为
`9.728314 s`，peak RSS 为 `94576 KiB`。其中内部审计计时 wall
`10.555863308999506 s`、CPU `8.887204744 s` 是整体 child 的子集，不相加。
采用一 CPU／一 BLAS 线程、512 MiB、180 秒 wall/CPU、8 MiB 单文件限额。

本次 14 项新 adapter 控制的完整 child wall 为 `21.969597663999593 s`，
CPU 为 `9.379202 s`，peak RSS 为 `69372 KiB`。这是独立的合成资格成本，
不是本次实际 strict child 的内部阶段。后续 metadata/witness 身份与范数
差的有理比较也单独计时，见 POSTRUN_INTEGRITY_V1.json。

总 logical/physical I/O 字节没有仪表化，结果保持 null。三份 NPZ 解码、
manifest 大小与文件 hash 不能代替真实 I/O 字节统计。

## 6. 证据与尚未覆盖的范围

公开 strict 结果 SHA256：
`31b0aa16a31154bb189610068af678570ee81e6248cc162089a15460f6e61222`。

operator receipt SHA256：
`dab3dcb0089d1cca5e87041516dd9f0d283ea5bed77d64a2918ec2846090d4ac`。

精确范数比较与 witness 完整性记录 SHA256：
`36076ea107d10401638c7296b002603b8ecfe052a1d64f1be288a525a9164ccf`。

private witness 为 201231 字节、权限 0600，SHA256：
`ddafbadc02505937e45f46a8e6a4f3d22603a2495d9b4fb3818dfdf51d9c50c1`。
它不在公开交付包中，只交给用户私有 Library。公开包包含源码、协议、
冻结与控制、聚合区间、记账及身份，不含任何真实参数数组或逐行 exact witness。

这六组仍是已经曝光的有限 captured features，没有新增独立 holdout。
本次不是 native Torch rounding 图、完整 encoder 或生成轨迹的执行证明；
也不证明自然泛化、多运营商并发事务、生产部署收益、HIA 生产能力或未知
历史权重的唯一可识别性。它闭合的是这一个新实际 F32 candidate 在固定
六组上的严格可行性、来源绑定和联合更新范数改善。
