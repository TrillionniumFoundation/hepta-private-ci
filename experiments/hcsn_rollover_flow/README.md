# Hepta Continuous Spiking Network

**[完整研究报告](RESULTS.md) · [54 项问题与证据](audit/issues.csv)**

**连续锁相**　[千层波形和误差证明](moving/LOCK.md) · [启动时直接求出增益及慢初值](moving/LAUNCH.md) · [周期信号反解时延](orbit_fit/LAG.md) · [事件时刻反传](events/README.md) · [零时滞多解与子步修复](events/FEEDBACK.md) · [五参数周期反解与设计](orbit_fit/README.md)

**群体模型**　[移动吸收壁和反射](walls/README.md) · [连续不应期与出生历史](refractory/README.md) · [有限矩反例与近似](refractory/MOMENTS.md)

**新数据**　[同权重 34 模块](sequence/PANELS.md) · [固定归约和权重复跑](sequence/REPEAT.md) · [17 个独立文件](sequence/FRESH.md) · [两次发放寻址](charge/ADDRESS.md) · [16 组字典迁移和补查](charge/GEOMETRY.md) · [384 次连续改权](charge/TIED.md) · [双胜回放](charge/SALVAGE.md) · [按需补位的上界](charge/ADAPTIVE.md) · [实际字节数](charge/WIRE.md)

**新路径**　[稀疏编辑的最小支撑](charge/SPARSE_EDIT.md) · [改权计时和回放](charge/EDIT_RUN.md) · [串行复用与按需补位](charge/STREAM.md) · [跨样本误差](charge/RESTART.md) · [67 拍最短复位](reset/OPTIMAL.md) · [可微规划](reset/SMOOTH_PLAN.md) · [一个单元连续累积并保存类别](charge/README.md) · [1,024 站直接设权和误差界](distributed/README.md) · [多类交叉熵](distributed/ENTROPY.md) · [第一拍传分数](onset/README.md) · [Rust 五字节回放](onset/native.json) · [FP32 失效与修复](distributed/MIXED.md)

**新证据**　[隐式反传与逆解](implicit/README.md) · [无限步脉冲](implicit/TUBE.md) · [逐步舍入](implicit/FINITE.md) · [同一槽重复覆写](overwrite/README.md) · [分数到两站转发](write/README.md) · [主动辨识](identify/README.md) · [扩散首退](exit/README.md) · [撤驱干预](sequence/RELEASE.md) · [位置记忆](sequence/MEMORY.md) · [提前识别](early/README.md) · [千层真实梯度](graded/README.md) · [快速覆写](overwrite/OBSERVER.md) · [交叉熵直解](entropy/README.md)

新增的[内生边界传输](moving/TRANSPORT.md)和[监督写入](write/README.md)给出何时可从分类分数进入持续发放。工程结果包括 [GPU 比较](sequence/README.md)、[更换训练人群的音视频对照](panel/README.md)、[旧知识保持](preserve/README.md)和 [Rust 运行时回放](runtime/README.md)。下面保留最初的构造与早期对照。

**研究结论。** 可以把 He–Xiong 的有限期限续债模型转成可微的神经元通道，构造静息和重复发放共存的二维系统，并且只用两次连续边界读数把状态传给下一层。对指定的受迫网络，全部仿射矩阵可以由目标轨迹直接求出。现有数据最支持把它作为流式编码器和可写入的短期状态模块，同时保留梯度微调与内容检索。通用多模态预训练、比 Transformer 更高的总体质量或能效、任意任务免 BP 均未得到验证。

本目录从 [主线 03d4c780](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03d4c78009b7bf05cb228671362ca09264eb29a2) 独立添加实验。沿用 R10 选定的双贴合合同，在独立解析实现上验证返回映射、可读时刻和局部反解，补充真实任务与反例。既有分支上已有 HCSN、双通道和直接写入工作，尚未建立整体构思的学术优先权。当前分支增加了可选的 Rust 共享编码器和报价接收器。未修改默认路径、在线模型或 HIA 分支。

## 1　从论文到神经元

He 与 Xiong 的 [Rollover Risk and Credit Risk](https://www.princeton.edu/~wxiong/papers/rollover.pdf)（Journal of Finance，2012）中，股权 $E$ 在最优违约边界 $B$ 上满足零值和零斜率。首达概率 $F$ 的右导数一般非零。若把它直接接到停止区常量，边界会出现折点。因此要区分两条可复核的路线。

- [原始定价核](theory/DERIVATION.md)保留有限期限的再融资项。以 $F(2-F)$ 生成边界零斜率的风险强度。股权通道为 Call 型，风险强度为 Put 型压力的神经映射。
- [总债双贴合](theory/contact.py)让总债 $M$ 与清算价值 $\alpha V$ 在同一边界处相切，联立求回收率与边界。所用工作点为 $B=57.825647061334$，$\alpha=0.939617135566$。这一额外条件一般不能与任意指定回收率同时成立。解析结果与原始参数校准、独立积分、Rust 正侧价格和偏导比较见[推导与核验](theory/DERIVATION.md)。

定义对数安全余量 $x=\log(V/B)$、静息余量 $b$、股权 $A=E/B$、总债损失 $R=1-M/M_\infty$ 以及恢复系数 $K=1+cA/(1+A)$。神经元为

$$
\dot x=-K(x)(x-b)-gR(x)+h+u,\qquad
\dot h=\epsilon[gR(x)-h].
$$

危险上升使 $R$ 增加，快变量进一步下行，慢变量 $h$ 随后抵消这股驱动。$K$ 控制回归静息的速度。撤掉输入后仅靠单个光滑自治标量无法往复振荡，增加慢状态使相平面产生周期轨道。股权和总债给出非线性系数，反馈、恢复时间与编码协议由神经模型指定。

**层间传什么。** 若合同固定，只传常数边界没有信息。可直接传安全余量，或利用 $B(\lambda C,\lambda P)=\lambda B(C,P)$ 发送动态边界。受迫编码器固定参考资产值，传 $s=\log(B_0/B_t)=x-b$。独立记忆单元也可把 $x-b$ 编进另一个报价的对数倍率。两者在各自约定下可逆。早期构造按当步输入重估。[共同负荷可约化特例](theory/DERIVATION.md)和[后续内生反馈](moving/README.md)则把特定未来负荷过程纳入求解。

## 2　发放、传播与反传

| 研究问题 | 核心证据 | 限制 |
|---|---|---|
| 撤驱后持续发放 | [固定参数区间证明](theory/PROOF.md)给出稳定静息点、一条排斥内环及一条跨越 $x=0$ 的吸引外环。外环周期约 61.989 | 每个窄截面区间中的固定点唯一，全局周期总数未知 |
| 原快慢单元能否转发 | 从 $(b+j,gR(b))$ 写入。低档 $j\in[0,.018]$，高档 $j\in[.05,.09]$。相隔 $17.9$ 至 $18.1$ 的两次读数各容许 .01 对数误差。[收紧后的界](theory/FAST.md)保证两档分别等待 1,238 和 613 即可开始转发 | 固定系数、无过程扰动的连续解。模型时间无量纲 |
| 有过程扰动时能否重复过阈 | [径向反馈变体](robust/ROBUST.md)在任意可测加性速度扰动范数不超过 .0003 下，仍可在 5.67 模型时间内读写。7 组共 2,352 条核对轨迹 | 新增径向项、旋转项和时标。常系数也满足证明，未覆盖布朗扩散 |
| 是否能组成网络 | [解析电路构造](robust/CIRCUITS.md)在每门至多 256 路输入时实现带正负输入的计数阈值、逻辑组合和有限自动机 | 需要初始化、时钟、可重置单元。电路可能指数增长 |
| BP 是否可用 | [两单元读写](theory/link.json)六个方向与差分最大偏差 $7.45\times10^{-12}$。[两层编码器](flow/results/check.json) HX 梯度最大缩放误差 $4.61\times10^{-11}$ | 适用于有限时间连续读出。硬计数、擦边事件与无限时类别需要另行处理 |

跨层双读取 $M_r^2=(\ell_1^2+\ell_2^2)/2$，$\ell$ 是已归一化的对数边界。下游写入

$$
j=\frac{.09 M_r^2}{\sqrt{.0004\cdot.0005}+M_r^2}.
$$

该连续函数使两档各自重新进入已证明的写入区间。单次采样会在外环通过静息余量时失去区分能力。间隔也重要，数值上间隔 30 的最坏相位 RMS 约 .00032，无法套用间隔 18 的界。训练宜在早期连续轨迹上读出，推理才选择状态保持或整数压缩。传统 SNN 同样可用代理梯度，特定事件模型还可对横穿时刻求导，参见 [EventProp](https://doi.org/10.1038/s41598-021-91786-z)。

## 3　早期实验与对照

下表为相近参数和相同交叉熵训练预算的首达风险变换版 `hx_safe`，同一组五个种子。它与上文自治双贴合层共用定价思想，参数、风险通道和任务均有区别。

| 任务 | HX | 二值 LIF | 小型 Transformer | tanh 递归 | HX 去风险通道 |
|---|---:|---:|---:|---:|---:|
| [手写数字](bench/README.md) | 95.39% | 90.83% | 97.00% | 97.06% | 95.44% |
| 数字缺一行 | 82.39% | 77.61% | 69.06% | 82.50% | 82.33% |
| [音视频四分类](bench/av.md) | 55.48% | 52.70% | 56.00% | 57.07% | 56.30% |

在 27 名测试演员上，HX 减 LIF 的配对差为 +2.78 个百分点，未校正的 95% 重抽样区间为 [+0.37,+5.15]。HX 减注意力为 −0.52，区间 [−3.00,+2.15]。同机每次音视频平均训练耗时 HX 4.22 秒、LIF 1.44 秒、注意力 1.61 秒。递归层流式推理的每层状态随宽度线性增长，历史长度增加时可保持固定大小。全注意力具有直接内容寻址能力且训练可并行，事件稀疏 SNN 可能节约更新次数。HX 的稠密传值与查表不自动享有这些优势，完整反向传播仍需保存历史或重算。

**真实多模态。** [缺失与融合实验](multi/README.md)发现直接混合的 HX 在屏蔽视频后从 53.22% 升至 56.48%。把声音和视频分开编码，视频用相邻差分及缩放，视频单路从 28.15% 升至 43.30%。融合 58.07%，相对纯声音 +0.19 个百分点，按人配对区间 [−0.33,+0.67]。同条件线性统计融合为 59.26%。研究对象是预提取摘要，需在原始输入上独立验证对齐和跨模态增益。

**因果预测。** [五个未参与拟合的 Rust 包](causal/README.md)提供 577,693 个目标字节。长检索配 HX 门为 1.7920 bit/byte，重置门仍为 1.7920，再重置检索为 2.2123。[相同 11 个训练参数的门控比较](bytectrl/README.md)中，HX、二值 LIF、局部单头注意力和双指数分别为 1.7912、1.7939、1.7926 和 1.7902。差距小，长程收益主要来自外部检索。建议保留内容寻址层。

## 4　直接写入能替代 BP 到哪一步

[目标轨迹逆控制](flow/README.md)先用训练数据构造每层希望达到的状态，唯一反解逐时刻所需驱动，再把驱动投影到可实现的仿射输入空间。每次重放实际下层轨迹后才求上层。有限输入和最终输出通常不足以唯一确定内部轨迹或参数。直接设权、事后编辑以及跨层梯度是三种不同操作。

- **从零直接训练。** 在新的五组数字切分上，达到相同 .30 验证平方损失的中位时间为 0.109 秒，四档 Adam 中最快一档为 0.653 秒，时间比约 5.97。目标收紧至 .25 后，直接写入通过 4/5，Adam .01 通过 5/5。RBF 核岭解 0.068 秒且最终更准。[散度选向](adaptive/README.md)让动作任务免 BP 从 83.51% 升到 92.64%，二阶统计为 94.71%，耗时更小。
- **局部编辑。** [两个真实 QVI 检查点](editing/README.zh-CN.md)均复现原分类。硬插值能纠正指定的 60/60 条，但留出从 93.11% 降到 86.76%，五次都触发回退。带保护的递归追加纠正 38/60 条，留出为 93.51%。应将知识保持和留出变化同时纳入写入决策。相邻研究包括 [AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)、[M-ORE](https://proceedings.mlr.press/v306/li26ji.html) 与[参数编辑干扰研究](https://proceedings.mlr.press/v306/ren26p.html)。本目录验证了局部代数原理，未复现这些论文的大模型基准。
- **顺序更新。** [800 条在线记录和 80 次读出实验](rewrite/README.md)显示下层一变动，旧上层统计会失效。固定表征时可逐条 Woodbury，较大批量改用累加 Gram 再分解。底层也改写时刷新上层可重现前缀解，随机批次总耗时约 406 对 508 毫秒。
- **保持与准确率。** [原生重放](native/README.md)逐项核对 19,842 个分数，3,487 条分类均一致。写入保持测试中，较强噪声下强化版改变 29/2,700 个判断，更快的三次多项式为 2/2,700。维持判断会一同保存原来的错误。

## 5　工程选择与复算

建议将 HCSN 作为可插入的分模态时间层，连接现有多模态入口、共享注意力或检索层和可校验的读出。以 Rust 执行连续内核、维护状态与更新权重。HIA 先负责[整数双读判定](native/README.md)，峰值版本已通过受限模型全输入验证。平方和版本的乘法超出当前独立模型范围。两者均未部署，暂无 HIA 端到端加速数据。

[审计范围、现有实现与云端状态](audit/README.md)和[54 项问题对照](audit/issues.csv)列出研究边界。首要未决项是新说话人与新录制条件下的跨模态增益、相同数据与算力下的长上下文预训练、含前端与重演的设备能源及时间、生产模型格式和在线回退。若先追求实用性，可让解析写入提供初始化或冻结表征读出，只有通过独立验证才保留更新。按边界轨迹可恢复输入的结果，跨用户共享完整轨迹也需评估信息暴露。

在本目录运行。实测 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、scikit-learn 1.8.0、mpmath 1.3.0、threadpoolctl、g++ 和 GMP，Rust 支持 edition 2024。主线基准对象需已存在于本地。默认验证不联网。详细复算入口在各节链接中。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B verify.py
python -B verify.py --proof
out=$(mktemp -d)
python -B -m flow.paired . digits "$out"
```

音视频与人体活动重放需要既有 `HCSN_R10_Evidence.zip` 内两个固定衍生文件，没有再分发原始媒体。音视频为 [CREMA-D](bench/av.md) 的 12×20 量化摘要，遵循 ODbL 1.0 与 DbCL 1.0。动作数据为 Reyes-Ortiz、Anguita、Ghio、Oneto 和 Parra 的 [UCI HAR](https://doi.org/10.24432/C54S4K)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，将各 128 点窗口分成 8 段，每段计算六轴均值和对数标准差。两者文件摘要由 `flow.paired.load` 核对。历史各轮已反复观察这些测试组，结果属于探索性比较。

```bash
base=$(mktemp -d)
unzip "$archive" HCSN10/model/clips.u8 HCSN10/transfer/har.npz -d "$base"
data="$base/HCSN10"
python -B verify.py --proof --data "$data"
python -B -m flow.paired "$data" av "$out"
python -B -m flow.paired "$data" har "$out"
python -B -m robust.circuits "$data" "$out"
```

下列命令从本目录进入 Rust 工作区。回到本目录后，使用上面得到的绝对数据路径重算接收器、写入、千层干预和区间证明。千层对照按同平台逐字节复核，跨平台浮点差异见[说明](depth/README.md)。

```bash
cd ../../codex-rs
just test -p codex-hepta-neuron
cargo build --release --locked -p codex-hepta-neuron --example hcsn_rollover
cd ../experiments/hcsn_rollover_flow
python -B verify.py --proof --depth --data "$data" --runtime ../../codex-rs/target/release/examples/hcsn_rollover
```
