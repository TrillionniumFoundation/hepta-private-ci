# Hepta 权重空间编程与无反向传播增量研究

日期：2026-12-08。本文为并行审查记录；主审计负责仓库覆盖、外部计算与最终合并。新代码未修改历史研究源。

## 结论

Hepta 已有全网直接构造、真实语言目标、隐藏接收器直接编辑和原始图文联合训练。下一步应对现有方法的局部逆问题和质量–时间曲线做实质改进，不应重复把“是否能写入所有权重”当作尚未完成目标。

最新 WSP 的证据支持直接修补局部故障、复用已有表示安装特定计算，以及从科学测量中直接校准少量参数。它没有建立任意全模态大模型从零训练的普适 BP 替代方案。Hepta 的解析结构可把编辑空间从无语义的数十亿标量收缩到边界、复位、时间尺度、风险反馈、低秩耦合等有意义的参数；这种约束是值得实现的优势。只有实际任务的同质量全流程时间才能证明加速。

## 1. 已有仓库工作的实质核查

以下均为固定源码及 JSON 的阅读与算术审查，本节不是历史训练的重新执行。

### WikiText-2 全网直接构造

`multimodal_prior_sources/wikitext2/direct/write.py` 把全部 `named_parameters` 先置 NaN，逐个写入 embedding、位置、QKV、输出、FF、LayerNorm affine 和词头，最后检查完整覆盖。其 34 个张量、1,144,579 个参数均被写入；初始随机种子变化不改变相同 writer seed 的最终权重。使用的是监督词频指纹、局部 ridge 和判别拟合；并非全网语言 NLL 的解析最小值。

`direct/matched_clock.json` 三个种子的直接构造测试 PPL 为 733.636 / 719.507 / 716.246，同时间 BP 为 664.421 / 658.271 / 693.406。已有无 BP 全网构造成立；该方法在已测 CPU 设置中的同时间语言质量优势不成立。

来源：固定提交 [76b1f4f...](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/direct)。主审计文件 `MULTIMODAL_PRIOR_AUDIT.md` 包含路径清单和身份校验。

### AudioMNIST 隐藏编辑

`audio_edit/receiver.py` 的 parent 是随机物理隐藏特征上的监督 ridge 分类器。迁移编辑冻结前层 encoder、标准化、已拟合 readout，修改 12×12 隐藏接收器的 144 个权重。第一层传递给接收层的只有边界。此结果超过最后一层编辑的范围，但不是已经端到端训练的深表征编辑。

`audio_edit/fit.py` 每轮选四个新/旧协方差方向与四个输出坐标，组成 16 个方向；每方向在 ±0.018 处执行完整前向，形成数值 Jacobian；随后 ridge、范数限制和离散 line search。它不执行 reverse pass，但属于导数近似驱动的优化。

`PRIMARY.json` 的 3 秒 CPU：direct 目标准确率 77.5463%、BP 78.4028%，两者三 parent 全通过目标提升/旧任务保留规则；direct 相对 rank-3 LoRA 高 2.0139 pp，但 direct 实际修改矩阵 rank 12。45 秒 direct 平均 78.6111%，仅 1/3 parent 过联合规则。不能用平均旧任务损失代替每 parent 规则，也不能把受限 rank-3 控制当作同自由度 BP。

来源：固定提交 [7dcce236...](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7dcce23693ad3d8a06283c41acd6715fcdee3990/qualification/hcsn_independent_audiomnist_20261127)。

### 原始图文训练

已核对 `raw_image_text/network.py`、`population_mixer.py` 与 `RESULTS.json`：图像 patch 卷积、文字 embedding 和共享时序块均真实训练；UCM 外部 HCSN concordance 0.604563，普通 smooth 为 0.602629，SDPA 为 0.602558，两个差值区间跨零。跨层有全残差 `h` 以及额外 boundary wire，所以这项结果证明了 raw joint encoder 实现，尚不能证明 sole-boundary 结构的任务优势。

### 原生 Rust WSP/NDU 接合点

另已阅读 main 的 `codex-rs/hepta-control-plane/src/wsp_evidence.rs`、`wsp_context.rs`、`wsp_fixed.rs` 和 `planner_weight.rs`：已有绑定模型、实现、数据 cohort、候选、恢复工件与成本的 WSP evidence 类型，已有注册 NDU profile/量纲/归一化接合及有向 Q32 区间转换。`plan_weight_comparison` 目前是候选与 abstain 的只读比较；它不自动授予模型启用或回滚权限，且不声称全局权重空间最优。实现新 hidden editor 时应复用这些接口，而不是重新构造一套脱离现有 profile 的 NDU 计价。

`codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs` 只读验证七特征 streaming ridge head，其 trainable mask 固定为 readout weight/bias，不能直接代表本次144系数 hidden receiver。后续需要专门的 hidden-site 适配和真实更新回执。这里核对的是代码职责，没有执行 Rust 构建。

## 2. 已实现的增量：完整接收器递归的解析前向敏感度

新增 `receiver_jvp.py`。它直接消费旧 `receiver.Cell` 与 parent dict，不改旧表、不改前向语义，也不调用旧 reverse 方法。对 16 个编辑方向一次携带方向导数，替代每轮 32 次扰动前向。

令方向导数以点表示，输入 drive 为 d，旧状态为 m、b_prev、feedback。完整传播为：

\[
u=\tanh(d+f),\quad \dot u=(1-u^2)(\dot d+\dot f),\qquad
b=\log(1+ku),\quad \dot b=\frac{k\dot u}{1+ku};
\]

\[
x=m+b_{prev}-b,\quad \dot x=\dot m+\dot b_{prev}-\dot b;
\qquad v=T(u,x),\quad \dot v=T_u\dot u+T_x\dot x.
\]

其中 T 是原分段双线性表，T_x 含原裁剪区间导数。然后对价格 feedback 的 tanh、下一步均值 `v[...,3]`、下一步 boundary 以及固定 readout 继续传播。固定初态 m=.18、b_prev=f=0 的切向量均从零开始，故没有漏掉反馈或跨时间依赖。

`fit_receiver_jvp.py` 保留原方向选择、ridge、范数上限 1.5、三个候选步长、校准目标与 development 规则。它支持 JVP 与原 h=.018 双侧差分，便于同一 host、同预算重新比较。计时从进入方法时开始，覆盖方向库、构造 Jacobian、求解、line search、development。仍需把共同 waveform/parent/key 和最终测试时钟并入最后全流程报告。

### 准确的可微范围

双线性表在网格节点的一阶导数不必连续；clip 端点处也可能不可微。JVP 在每个已选分片内精确，在节点采用与原 reverse 一致的分支导数。它不是“处处存在经典导数”的证明。有限差分跨分片时估计的是割线，增大步长也可能给更适合大步更新的平均方向；因此不能从更精确局部导数推出更好的任务质量。

### 已完成验证

`validate_receiver_jvp.py` 将新实现与原始 receiver 前向、原始手写 reverse、独立方向有限差分三方核对。第一次运行使用明确标识的合成表，仅作为递归微分验证：

| 检查 | 实测 |
| --- | ---: |
| 原始/新前向最大绝对差 | 1.55×10^-15 |
| 原 reverse 与 JVP 损失方向导数最大绝对差 | 2.43×10^-17 |
| 不跨分片 h=10^-7 的有限差分相对差 | 7.66×10^-8 |
| 原 h=.018 的有限差分相对差 | 2.09×10^-3 |
| h=.018 全方向正反扰动的分片坐标变化数 | 2,639 |

在 240 个合成 key 序列、6 步、12 单元、16 方向、15 次交错重复的 Jacobian 构造微基准，新 JVP 中位 0.02065 秒，原差分中位 0.10102 秒，即这一子步骤约 4.89 倍。此数字不包括数据/方向库/求解/line search/dev/test，也不构成 AudioMNIST 端到端加速或质量结果。实际 law/parent 的复核将写独立 JSON，保留本 fixture 结果。

## 3. 直接闭式读出可做到什么

对固定解析特征，令 K0 为要保护的特征、K1 为新目标特征，W 为旧线性映射，R=Y1-WK1。设

\[
P=I-K_0K_0^\dagger,\quad A=PK_1.
\]

精确保留与精确新映射同时可行，当且仅当

\[
R=RA^\dagger A.
\]

此时最小 Frobenius 范数更新为

\[
\Delta W=RA^\dagger P,\quad\Delta WK_0=0,\quad\Delta WK_1=R.
\]

证明来自可行更新的每行必须位于 K0 左零空间；在该子空间上解 \(\Delta W A=R\)，Moore–Penrose 逆给最小范数解。若新点属于已保护 span 且要求改旧输出，A=0 而 R≠0，直接可判不相容。严格保护充满整个隐藏空间时，任何非零新编辑都被排除。

独立合成脚本 `analytic_readout_edit.py` 在 20 seeds 检查这一代数：最大拟合相对残差 2.97×10^-14，保护点漂移 1.38×10^-15，所有冲突实例均被识别。它还显示未保护输入的旧输出平均 RMS 漂移 0.2295，明确说明保护有限 span 不是全局零遗忘。此检查不是仓库首个直接编辑结果，也不是隐藏层或大模型训练复现。

若把同一想法移到非线性 hidden JVP，得到的仅是一阶保护；需要完整前向 retention 检查和 trust region，不能把 \(J_{old}\delta=0\) 等同于旧任务绝对不变。

## 4. 截至当前检索的最新 WSP 主来源

下面保留发表状态，避免将最新预印本与已发表会议论文混同。文中列举数字为作者报告，未在本研究中复现。

| 来源 | 实际贡献与对 Hepta 的意义 |
| --- | --- |
| [Sparks of Weight-Space Programming，作者文章，2026-11-02](https://rikiyat.github.io/blog/weight-space-programming/) | 已训练 Qwen3.5-0.8B 通过修正循环方向提升给定思考模式；原文有失败尝试和逐试验工具预算。可借鉴诊断–定位–程序化写入，不能把思考循环修复视为从零学习所有知识。 |
| [WeightLoop，arXiv:2611.07319v2，2026-11-14](https://arxiv.org/abs/2611.07319) | 从实验测量校准预训练 scientific predictors；4 模型主要误差下降 5.10–18.56%。适合 Hepta 小参数校准和闭环可复用编辑程序。 |
| [WSP-Scope，arXiv:2611.09382，2026-11-06](https://arxiv.org/abs/2611.09382) | 16 条轨迹、7 基准、0.8B/9B；局部编辑可有效，但 6/16 最终保留原权重。提示成功率和弃用率也必须报告。 |
| [WeightCode，arXiv:2611.25476v2，2026-11-26](https://arxiv.org/html/2611.25476v2) | 程序重读各网络后构造新编辑，优于简单复制固定补丁；给定规则/示例可安装受限新计算。§A.1 报告首次构造 30–130 分钟、部分会话 $5–13，复用几分钟。匹配样本/checks 不等于端到端计算预算相同。 |
| [Bench the Weights，arXiv:2611.37936，2026-11-27](https://arxiv.org/abs/2611.37936) | 42 个已训练、被注入少量可逆故障的网络，最高 230M 参数；最佳代理平均恢复 80% 丢失性能。是修复能力证据，不是正常模型预训练对比。 |
| [Edits Without Abilities，arXiv:2611.39858，2026-11-29](https://arxiv.org/html/2611.39858v1) | 六个文档/视觉推理任务显示可修格式/读出错误，但未补足缺失感知能力；teacher forcing 和代理指标可夸大冷测收益。适合设计 raw modality 的真实生成评估。 |
| [Qwen inference-configuration 预注册对照，arXiv:2612.05890，2026-12-03](https://arxiv.org/abs/2612.05890) | 未编辑模型关闭 thinking 得 43.4%，回收约 82% 原始 gap；编辑+thinking 仍高 7.85 pp，但生成 token 是其 5.9 倍。Hepta 必须加入推理配置/输出预算控制。 |

经典编辑方法也要严格分类：[ROME，NeurIPS 2022](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html) 的权重写入虽闭式，但目标 value 求解含优化；[MEMIT，ICLR 2023](https://memit.baulab.info/) 批量写入事实不是无监督从零模型构造；[MEND，ICLR 2022](https://openreview.net/pdf?id=0DcZxeWfOPt) 明确使用梯度并训练编辑器；[AlphaEdit，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/29c8c615b3187ee995029284702d3f43-Paper-Conference.pdf) 保护 key 子空间，实践中的特征协方差阈值不能被解读为全局精确保留。

[REA，arXiv:2610.42053](https://arxiv.org/abs/2610.42053) 是异步 brain/cerebellum 的路由运行时，适合借鉴快策略不等待慢代理、共享预算和恢复逻辑，不是直接权重编辑算法。[REPA，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d9e42b4d7163931f3689d6d6fbaa11d0-Abstract-Conference.html) 是 diffusion 训练的表示对齐正则，仍用 BP。

## 5. SNN、Transformer 和 SSM 的比较应修正什么

硬阈值 SNN 不等于无法精确 BP。[EventProp，Scientific Reports 2021](https://www.nature.com/articles/s41598-021-91786-z) 通过事件时刻隐函数导数计算梯度；[AISTATS 2023 的前向精确梯度](https://proceedings.mlr.press/v206/lee23b.html) 也已成立。Hepta 的核心新内容应在经济学自由边界、risk/continuation 双通道和动力学组合，不应声称首次使 SNN 可微。

[Mamba-3，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html) 已把连续状态空间、较丰富的离散化、复值状态与 MIMO 结合，比较对象不能只停留在朴素 RNN 或低效 attention。[SpikingLM，ICML 2026](https://proceedings.mlr.press/v306/liang26ae.html) 则通过分布缩放和 Spike2Max 改善深脉冲语言模型，说明现代 SNN 已对死神经元与 token 竞争做了专门工程。

以下是本研究的工程推论：连续边界信号若每 token、每单元密集传浮点值，不会自动得到二元稀疏 SNN 的能耗优势；任意依赖 hidden state 的非线性自由边界，也不会自动得到可结合的并行 scan。固定大小状态会压缩历史，需检验精确复制、多键检索和长程绑定。解析式会减少求解开销，但 exp/log/CDF、table gather、状态网格与低算术强度也可能使 GPU 内核变慢。

## 6. 当前应锁定的配对实验

1. 保留 AudioMNIST 原三个 parent、同校准/dev/speaker 测试划分、同144权重site、同旧任务保留规则；同机重新跑 finite-difference direct、JVP direct、full-site BP。LoRA 加 rank12 或按实际自由度配平；rank3 保留为受限参照。
2. 首先对相同固定轮数比较：数值差分误差、每轮 Jacobian/求解/评估成本、最终更新和任务质量。再按3/15/45秒CPU预算比较，并另外计 wall。固定轮数验证不能替代同时间结果，反之亦然。
3. 计入共同 waveform processing、parent/key 提取、方向库、全部候选 forward、development、编辑写入、冷测。首次编辑成本与程序复用成本分开报告。LLM token成本和运行成本单列。
4. 预先冻结验收规则：每 seed 新任务提升且旧任务保留；目标质量达到时间；多 seeds 和按speaker配对区间。不能在观察旧test失败后重新选阈值或checkpoint。任何当前已见测试集上的调试结果应称回放/开发性复现，新泛化主张要另留未用cohort。
5. 对原始图文和 WikiText，在既有真实结果上测试同一解析JVP/结构编辑方法；先确认是否改善NLL与外部concordance，再谈全模态大模型训练优势。原1B模型的早期更新执行记录有价值，但未完成质量曲线，不能拿参数规模替代结果。

## 7. 可直接复用的文件

- `receiver_jvp.py`：同 site 解析前向敏感度。
- `fit_receiver_jvp.py`：原预算和选模逻辑的低侵入适配。
- `validate_receiver_jvp.py`：原前向、原 reverse、有限差分和子步骤时钟核验。
- `receiver_jvp_validation.json`：明确标记合成表的首轮微分结果。
- `analytic_readout_edit.py` / `analytic_readout_edit_results.json`：固定特征受保护更新的代数验证及不可兼容反例。

实际 Audio 数据/参数上的结果应另附，不覆盖上述 fixture 来源记录。

## 8. 真实已训练参数上的数值复核（本轮新增）

已经恢复并用原始 SHA256 核对的金融表、三个 parent 及真实输入，运行新 JVP。为了保持实验边界，预先固定选取120个旧和120个新输入、交错排列；只读取原 NPZ 的 `x`，不读取 `y` 或speaker，不进行拟合和模型选择。`prepare_cloud_probe.py` 产物只含 keys，云端包没有标签。

| parent | 原前向最大误差 | 原reverse方向误差 | 最佳片内FD相对误差 | 原h=.018相对误差 | J构造中位加速 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 271 | 8.88e-16 | 6.25e-17 | 9.67e-10 | 4.7947% | 4.75× |
| 577 | 7.49e-16 | 6.25e-17 | 7.24e-11 | 0.9902% | 4.89× |
| 911 | 6.66e-16 | 2.78e-17 | 8.27e-11 | 0.6642% | 5.11× |

三个 parent 的 h=.018 正反扰动分别跨越8,812、10,857、9,495处分片坐标。速度仍仅指16方向 Jacobian构造，15次交错重复；完整编辑器是否更快达到保留条件下的任务质量要由另附配对预算实验决定。

`cloud_probe/results/SUMMARY.json` 与三个逐parent JSON保存完整结果；真实表 SHA256 `b855cd051381570af919ffd5b4b6e7efdb5051947de6f86d3861ecc87e3f4ba7`，原 receiver SHA256 `fc8f2ce52a73db8850972a4f491dd47b09af8a726a6d0cb4c50ea9c33a0e033b`。

另用一个明确标记的合成单步 |u| 表验证了精确网格节点的例外：u=0 时选定分片 JVP对正/负两个方向为+1/-1，真正单侧方向导数均为+1，而centralFD约为0。这说明片内精确性不能被偷换为跨节点经典可微性，详见 `knot_convention.json`。

## 9. 严格权重程序与 JVP 的边界，以及一个实际可编译的增量

[WeightCode 的主实验协议](https://arxiv.org/html/2611.25476v2) 明确排除针对网络输出目标的梯度或有限差分优化、由标签目标确定权重的线性求解及迭代标签驱动更新；它允许统计分析、谱分解、无标签拟合，以及依据无标签旧输出变化界限选一个总编辑强度。因而本轮 JVP 应称为**免反向传播的导数优化**，原 direct 方法应称为**有限差分导数优化**。两者都不是该严格协议下的纯权重程序。WikiText 的全网统计构造也要根据其具体标签目标使用方式单独分类，不能只因没有 `backward()` 就归入严格 WeightCode。

为补齐这一概念差距，另冻结一项独立探索：`STATISTICAL_WSP_PROTOCOL.md` 和 `statistical_receiver_wsp.py`。它不改变四臂配对预算实验。实际 AudioMNIST receiver 的隐藏驱动是行向量 `k @ W`，W 为12×12且无独立偏置。对固定线性变换T，`W' = T @ W` 精确实现 `k @ T @ W`，所以能够把统计域校正编译进这144个已有参数，后续反馈、初态、表查值及固定head仍由原代码执行。

程序只解码旧域和新域calibration的x，汇总六个时间位置的未中心化二阶矩 Cold/Cnew。令 A=Cnew+eps I、B=Cold+eps I、eps=10^-3(trCold+trCnew)/(2d)，采用对称正定传输

\[
T=A^{-1/2}(A^{1/2}BA^{1/2})^{1/2}A^{-1/2},\qquad T^TAT=B.
\]

随后把 `Wα = [I+α(T-I)]W` 写入原site。α先受相对Frobenius变化≤0.5约束，再只沿预定二分网格选择旧cal父模型预测分歧≤1%的最大候选；不读取真实标签，不计算输出目标导数，不解标签目标回归。非正定或非有限谱导致KEEP。所有三parent候选和输入/source身份先封存，再由独立进程单次读取dev标签，按新域至少+2pp且旧域不低于-2pp作候选接受判定。不读取historical test或reserve，也不根据dev反馈重写公式。

对同一有限calibration面板及任意未知标签，准确率变化的绝对值≤预测分歧率，这是逐样本0/1正确性指标的直接不等式；它不是对未见speaker的泛化保留定理。程序存储完整统计矩阵、原/候选无标签cal输出、候选W、源文件哈希和dev logits，便于独立复算。

这项方法依赖“新旧域差异有可用的线性二阶统计成分”这一先验。边缘矩匹配不识别条件标签关系，无法保证改善语义分类。一般仿射映射 `kT+b` 要求额外常数项 `bW`，现有无偏置W不能对任意k表达；程序不会偷偷新增偏置。如果旧key矩阵满列秩，要求每个旧预激活严格不变会迫使ΔW=0，因此这里使用较弱的有限面板输出约束。上述限制来自现有计算图，不是训练器选择可以消除的。

成本须包含统计和谱分解 O(Nd²+d³)、编码、一次父模型输出与最多14次候选输出、写入和哈希；dev验证另列。首次程序研究/LLM成本、已有parent训练和数据恢复不能隐去，复用程序成本可以单独报告。冻结时没有读取本项dev结果，因此尚未声称这项编译产生质量或时间收益。

## 10. 冻结方案执行后的实际判定

上述方案现已完成真实数据执行，完整报告见 `PAIRED_AND_STATISTICAL_RESULTS_ZH.md`。同site配对采用3/15秒CPU预算、三个原parent、四个原定arms；JVP在3秒新域78.4954%，BP79.7222%，JVP−BP配对speaker区间为[−2.2685,−0.2315]pp。15秒JVP为78.8889%、FD78.2407%，差+0.6481pp，区间[+0.0231,+1.3657]pp；对BP的差异区间跨零。JVP两档均仅2/3父模型同时通过新域增益与旧域保留条件，未取得全面替代BP的质量/时间证据。独立180项输出复算均通过。

严格无标签统计编译也只执行了一次：三个W确实各改144元素，old-cal输出翻转3/300、2/300、3/300，二阶矩gap均下降；但dev新域变化分别−0.4167、−0.6250、+0.6250pp，接受0/3。完整compile+dev子进程0.698563秒不能被称作更快达到目标质量，因为其质量门槛没有达到。该候选按预定规则全部退回KEEP，没有看历史test或按dev再调整公式。

云正式配对科学提交为0；真实结果在Linux scratch完成。首次本地尝试因保存文件时磁盘满、在seal/test前失败，同封存包在新目录无改动重跑成功。公开仓库通过语义化输入、命名array ZIP records和重建器保存原科学文件，单文件遵守512000字节上限；原archive容器及未公开操作路径不被伪称为公开字节相等内容。前文的规划和冻结时状态应结合本节的实际结果理解。
