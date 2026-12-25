# HCSN 固定分支增量审计

本报告只读核对 2026-12-25 可见的固定仓库快照。**此增量已有可执行神经元、真实任务比较、局部学习和原生 HIA；尚不能证明七谱系生产系统已经集成、形成 RSI 或普遍优于既有神经网络。** 下文实验数字均来自该分支留存的历史结果，本轮没有重训、重评分、加载其原生镜像或重跑验证器。

## 1. 固定对象与完整覆盖边界

- 分支：`research/hcsn-independent-audit-20261225-eff61133`。
- head：`c5bc758296329b443fce90f6ecb058b0830dc2d6`；tree：`e6e59593178ec525924fced20dac2bb7cd32b115`。
- 比较基线为旧 main `c85ff8b89a7111f5deb37e0c42434ab78dac2026`；tree：`83d6fe615215f8d2b1b6b0edc34e96d89c1634ad`，不代表随后移动的 main。
- GitHub compare 报告 ahead 97、behind 0，只返回 300 文件。本轮另取两个完整 Git tree，比较路径、类型、mode、blob ID：旧树 18,326 路径，新树 18,829 路径，**503 项变化全部为新增**，compare 文件列表漏了 203 项。
- 完整的是 tip 间对象/路径差分，不是 97 个中间提交的逐行语义审查。定点取得并审阅 48 个公开文本对象；大型结果 JSON 读取构建信息、结构与相关统计字段，没有人工逐项复核所有逐种子预测。
- 未读取原始私有运行包、撤回原件、数据集压缩包、媒体或原生镜像二进制。公开记录中的历史摘要不等于恢复私有原件。未执行全仓 CI，也未把分支自身的“大范围审计”算作本轮直接覆盖。

| tools/hcsn/ 下新增目录 | 路径数 | 性质 |
|---|---:|---|
| correlated_credit_20261225 | 47 | 共同压力、末标签似然、解析梯度、EM、合成对照 |
| liquidity_limit_20261225 | 9 | 既有 Rust 定价内核的参数域扩展 |
| paired_renewal_20261225 | 390 | 配对群体、报价、重置、真实任务、编辑及 HIA |
| probability_write_20261225 | 5 | 概率目标多面体的几何 oracle 与核对 |
| public_binding_20261225 | 14 | 公开字节后继绑定和既有镜像的历史重放 |
| renewing_credit_20261225 | 38 | 隐压力保留/刷新及完整负结果 |

503 项没有现有文件修改，也没有生产 Rust crate、七谱系 owner、服务入口或部署配置新增。这仅约束上述两树增量，不能否定其他分支已有的候选接线。完整差分保存在本任务 scratch 的 `hcsn-delta-audit/tree_delta.json`，完整 head 索引为同目录 `head_tree.json`。

## 2. correlated_credit：有相关性建模收益，没有 EM 普遍提速

[model.py][CM] 的生成器以 Tⱼ=Xⱼw+κZ+τεⱼ 的正负决定写入；末标签来自最后写入的符号。拟合收到 X、候选符号和末标签，没有收到真写位置、Z 或真权重。固定正权 Gauss–Hermite 节点定义离散潜变量模型；精确后验/EM 是对这个离散模型而言，不能替代连续积分全域误差界。

[fit.py][CF] 固定 4 种子×2 相关强度×2 样本量×8 方法，共 128 fits，长度 12、维度 24、64 节点、24 迭代；验证最优选择包含共同初值。解析梯度与 AD 使用同一 SciPy L-BFGS-B、初值、约束及选择。calibrated 组知道真 κ，与 estimated 组信息不同。

| 条件 | independent L-BFGS 测试 NLL | estimated L-BFGS 测试 NLL |
|---|---:|---:|
| ρ=0，n=256 | .371443 | .378880 |
| ρ=0，n=1024 | .327169 | .326091 |
| ρ=.75，n=256 | .504156 | .470599 |
| ρ=.75，n=1024 | .470652 | .443600 |

表为 [SUMMARY_CPU][CS] 四种子均值。高相关、大样本准确率从 78.6865% 到 79.2969%，而 κ 估计均值 .369009，真值约 .433013；预测改善不等于参数恢复。解析梯度与 AD 的选中参数最大差约 3.94e-15；AD/解析配对完整计时比中位数为 1.034–1.405，收益有限。AD/EM 比为 .625–.961，EM 在八个同模型条件中更慢。[RESULTS][CR]

oracle 验证 NLL+.02 只用于事后计时，不参与更新/选择；高相关、大样本 estimated 组 3/4 初值已经过线，不能把这些达标时间当更新速度。[CF][CR] [EXECUTION_CPU][CE] 保留初次超时及一项旧 Conserved 检查失败，后用不变科学源码补齐 3 面板，完成 16 面板/128 fits。Colab 请求停于 PLANNED、AUTH_KEYRING_LOCKED，结果来自配置的 CPU 主机。计时含构造、拟合、逐步验证，排除最终测试。

## 3. renewing_credit：时变隐状态实现成立，优化负结果明确

[renewal.py][RM] 用 Pα=αI+(1−α)1πᵀ 描述压力保留/刷新，α可解释为 exp(−νΔt)。代码保留“当前符号是否等于末标签”的两个状态，执行前向/反向消息及后验矩；Schur 补处理 κ 非负边界，α 的 EM 更新为后验保留概率均值。Cholesky 缓存减少重复求解，仍然存在反向消息与数值优化，不是取消一切反向计算。

[fit.py][RF] 为 4 种子×α∈{0,.5,.9}×4 方法，共 48 fits；长度/维度均为 8，train/validation 各 512、test 2048，32 迭代。全部从 w=0、κ=.25 开始，动态 α=.5、静态 α=1。连续高斯生成器与有限节点拟合有区别；分辨率诊断只在选中参数及 64 个测试样本上进行。

| 真 α | static EM NLL | renewal EM NLL | renewal L-BFGS NLL | 同模型 AD NLL |
|---|---:|---:|---:|---:|
| 0 | .454282 | .452762 | .429178 | .429178 |
| .5 | .464037 | .466484 | .438155 | .438155 |
| .9 | .463605 | .472708 | .439816 | .439816 |

[SUMMARY_CPU][RS] 中动态 EM 达标 0/12，动态 L-BFGS/AD 均 12/12，没有初值已达标。EM 目标单调不代表在预算内足够快。AD/解析时间比 .946–.958，解析版反而略慢；AD/EM 为 .683–.778。**缺 static L-BFGS**，故静态 EM→动态 L-BFGS 的差同时改变模型和优化器，不能独立归因于刷新机制。

α估计均值约 .403/.692/.866，没有恢复真值 0/.5/.9。该 emission 是每帧高斯阈值概率 Φ，不是整个窗口的连续路径首达概率。[RESULTS][RR] [EXECUTION_CPU][RE] 记载 CPU、12 面板/48 fits、各阶段 exit 0；269.510 秒拟合、274.054 秒含检查，均是历史执行。

## 4. paired_renewal：四个数学层次不能合并成全网定理

**合同定价。** 原始自由边界/贴现首达量构成速度曲线。新增放弃权 P=E−U 引入“界下仍被迫融资”的反事实现金流；[OPTION_ZH][O] 明确这是新增假设，且冻结合同/债价表，不是策略变化后的全市场再均衡。光滑粘贴或最优停止论证不自动证明神经网络可学习。

**配对群体和传输。** [paired.py][PP] 实现互补相位密度、群体通量、半衰滤波及两路边界坐标；decode 用两路之和消除相位项，恢复速度。invert_speed 只接受 0<v<1；静息/饱和区没有唯一逆。恢复群体速度不等于恢复任意个体脉冲列或全部上游输入。

**有限年龄重置。** [maturity.py][MP] 用当前和前两帧速度实现三龄群体，接收端恢复当前量、上次均值及通量差。[MATURITY_ZH][M] 给出 M 组的相位差时间导数行和≤2ρM；M=3 的乘积接收量扰动界为 (6+6ρ)e=11.1e。未重置累计相位在 v=.5 处行和 ρ(4n−2) 随长度增加。此界还要乘速度导数及投影范数，不是全网梯度下界、任意反馈拓扑稳定性或有效长期记忆的证明。[feedback.py][PF] 的另一收缩结论只针对指定 feedback=.25、retain=.75。

**首次离开和带噪保持。** [first_exit.py][FX] 确有离散帧的首次离开计算：反解单帧速度，用高斯 CDF 构造次随机矩阵，比较 64/128/256/512 个有限体积单元，以矩阵幂求首次穿零概率。它没有求每帧内连续资产轨迹的穿越，也没有任意移动边界的严格全域离散误差界。[ROBUST_ZH][RO] 的有界干扰保持及 5/6 帧写入要求控制器能区分写入/保持或满足幅度分离条件；高斯噪声不能套用“永远不超过固定界”的结论。

这是工程机制及数学模型研究，尚无生物证据把金融变量直接认作细胞机制；也没有证据要求七谱系全部采用相同 HCSN 神经元。

## 5. 真实数据的收益与负结果

[主 README][P] 汇总 HAR/SHD/CREMA-D；[active REVIEW][AR] 明确部分受试者、说话人、演员或语料已在项目使用。任务内分离仍可衡量该任务内泛化，不能升级为项目级“未见新域”独立确认。SHD 等事件时钟利用整段录音归一化，应与即时因果流式输入区分。

| 历史对照 | 结果 | 结论边界 |
|---|---|---|
| HAR 早期五种子，窗口准确率 | HCSN 89.96%，LIF 87.61%，Transformer 91.67%，去相位 90.13% | 优于这组 LIF，未优于 Transformer；相位必要性未成立 |
| HAR 输出重报价，三种子 | 直接写入 89.6505%，同形 BP 89.6392% | 近似得分不等于通过等效检验 |
| HAR 内部反馈重报价 | 直接写入 87.0037%，BP 88.8474%；直接写入验证未过 90% | 动力学变化可使原写入策略失效 |
| 真实文本 900 步四种子，bit/byte | 定价三龄 3.0109，去相位 3.0104，GRU 2.9850，四字节前馈 2.9225 | 300 步早期排序反转；长训不是最好 |
| 同中心/斜率速度消融，第二段 bit/byte | 放弃权 3.0318，原双敞口 3.0197，sigmoid 3.0345 | 无可靠放弃权专属增益 |

[quote_labels.py][QL] 各层用实际候选报价特征选择，再用验证集选择四个分类头惩罚；写入位于 inference_mode，没有对其训练损失调用反传。候选设计、制表、数据准备、历史开发仍是信息和成本条件。[quote_summary][QS] 的验证 90% 中位时间：直接写入 3.461 秒、BP 11.575 秒，约 3.34×；完整拟合为 3.461 和 22.129 秒。九人同权差仅 +.0623 个百分点，95% 描述区间约 [−1.85,+2.20]；窗口数不能替代独立受试者数，CPU 子流程时间比不能外推整个研究活动。[QUOTE_ZH][Q]

[LONGER_ZH][LG] 中定价相对指定 sigmoid 改善 .01659 bit/byte，但三龄相对去相位为 +.00045，交互没有稳定收益。物理报价与坐标路径预测接近，一次主机运行却为 .359 对 .033 秒，语义接近不等于费用相同。[OPTION_RESULTS][OR] 留存两次 exit 137 中断与完整行恢复，单次拟合表不包含所有恢复/开发费用。

## 6. 局部权重编辑与概率目标：保护范围仍有限

[local_edit.py][LE] 以已知可达教师轨迹为目标，解码速度、反解驱动，再把更新限于旧输入零空间；基本形式 ΔW=N(KN)⁺(U−KW)。残差必须在 KN 值域内，保护方向占满空间、冲突目标、饱和或病态条件数均可阻止写入。代码主动构造教师权重/轨迹，不能解释成从任意末奖励生成全部隐层目标。

[guarded_write.py][GW] 用残差区间和受保护线性分数给出最坏改进界，负界时零更新；保护的是给定有限子空间和固定特征，不是全部旧任务或闭环长期效用。

[probability_write/PROOF][WP] 与 [polytope.py][WC] 将 aⱼ≥|dⱼ|、Σaⱼ=1/√2 施加于绝对目标而非残差，实现 O(k log k) 投影和线性 oracle；范围 1–32 pair、CPU FP64。代码按概率质量缩放容差、用总质量收紧单对上界，避免巨大冗余箱体放宽概率检查。

**合法目标仍不保证更新后输出合法。** 仓内反例 s=1/√2、base=(s,2)、λ=1/4，目标残差 T=(0,s−2)，闭式更新 Δ=.8T 后最小预测概率为 .1−√2/5<0。严格输出合法需在 Δ 上再加仿射概率约束、求受约束 QP；后续问题虽已推导，此目录没有实现它的可行性判断、求解或回退。这不能标记为已闭合。

## 7. 原生 HIA 的真实范围

| 历史证据 | 已记录的执行 | 尚在宿主或范围之外 |
|---|---|---|
| NATIVE_ZH、native.json | 标准化 8×12 输入后的两层投影、查表、相位、压力、汇聚、分类均在 HIA；2,947 窗、3,836,994 整数字零差异 | 原传感器预处理、训练、制表、加载 |
| QUOTE_ZH、quote_replay.json | 动态报价四次共 24,401,160 输出字、9,053,184 报价；整数逐字一致，分数最大误差 8.35e-6 内，判决不变 | 仅列出输入/模型的核对，不是全域量化定理 |
| learn.hepta、learned.json | 上下文、组符号及末标签→矩累计、整数开方、24 系数归一；100 次训练、53,760 决策 | 特定标记统计结构，含几何离群点捷径；非通用隐层信用 |
| NATIVE_EDIT_ZH | 原始 ASCII 字节→局部稀疏权重；18 作品+5 边界例的后继格式逐字一致 | 小后缀统计模型；常数表、排序、打包有宿主步骤 |
| public_binding | 既有镜像历史 28,672 原生调用；整数/box/误差界失败均 0 | 没有新编译、issuer artifact 或部署采用 |

上述分别核对 [原生说明][HN] [native.json][HF]、[quote_replay][QR]、[LEARNED][HL] [learn.hepta][HC] [learned.json][HR]、[NATIVE_EDIT][HE] 和 [公开 EVIDENCE][BE]。本轮逐行读学习 HIA 源与相关宿主学习实现，没有逐行审完全部生成分类汇编。

固定合同前向三次中位数：逐窗 HIA 1.144 秒、逐窗 PyTorch 1.561 秒、批量 PyTorch .199 秒；排除打包/编译/预处理，没有批量吞吐优势。[HF] 此 Q22 profile 是最近舍入、平局向正无穷；本轮 vector_readout 的 Q24 ties-to-even 是不同协议，不能直接互换权重、状态或误差界。[HN]

[公开 verifier][BV] 固定 manifest、检查公开源码/对象/镜像摘要、拒绝链接，在临时字节快照执行 qualifier 并事后复查。它提供公开身份链；[EVIDENCE][BE] 明确 issuer_artifact_created、registry_publication、new_native_build 均为 false。旧 binding 对净化后 receipt 仍应拒绝，不是恢复私有材料或重签旧证据。[README][B]

## 8. liquidity_limit：有效的静态数值域扩展

[build.py][LB] 钉住四个既有 Rust 源 blob，复制到临时目录，将唯一 LOWER 声明中的流动性下界 .002 改为 0，用同一 rustc 编译旧/新 profile；公式内核不变。它扩展参数域到 [0,.04]，没有增加神经元 reset、学习或 HIA 指令。

[VALIDATION][LV] 记录 1,080 值案例、59 完整十坐标 Jacobian、100 位参考；最坏混合值误差 2.36e-14、Jacobian 6.23e-14，15 重叠案例一致、21 非法输入拒绝。REPLAY 是已保存输出的复核，不是第二批独立 native 试验。[README][L] 区分固定 x=log(V/b) 与固定 V 导数：Yθ|V=Yθ|x−Yx·bθ/b。股权界上零斜率不能套于 F/G。有限点检查不是全域浮点证明或神经预测质量收益。

## 9. 七谱系映射与下一步

下表是研究职责映射，不是该分支已经完成的生产七细胞连线。

| 谱系 | 可采用的机制 | 仍需直接验证 |
|---|---|---|
| PERC | 双通道活动域表示、接收器与时间尺度消融 | 共享编码器之外的净收益、饱和信息损失 |
| MEM | 三龄重置、标记改写、冷恢复、有限保护编辑 | 长期任务记忆、未覆盖旧任务保持 |
| PRED | 相关/刷新序列似然、辨识与校准诊断 | 非合成任务、同优化器静态对照、漂移可靠性 |
| CTRL | 反馈、合同状态、写入/保持调制 | 标记来源及跨细胞组合稳定性 |
| ACT | 数值输出和状态协议可复用 | 本增量无实际环境动作闭环收益/权限证据 |
| VERIFY | 凸界、误差核对、公开身份及失败留存 | 输出可行 QP、生产模型/状态接纳 |
| LEARN | 矩估计、局部逆写、minimax、解析序列梯度 | 通用末奖励隐层目标、跨任务正迁移、持续净改进 |

架构上可以保持共享底座和逻辑 cell，并让状态/更新器成为显式版本化 profile；无需从这些证据推导“每神经元一个进程”。接纳 HCSN 必须约束完整权重、表、归一化、时间单位、量化/舍入、初态、reset、跨帧顺序和恢复状态；此增量没有修改对应生产 owner。

下一步最有增量价值的是：同优化器静态/刷新对照，分离模型与求解收益；共同分析 reset 与跨 cell 耦合；在明确可行域内实现严格输出可行编辑；把一个冻结模型沿真实 Reader 接入普通任务闭环，记录质量、保持和全部成本。已出现的长训排序反转、参数不可辨识与负迁移应继续保留，不能用更多内核数量代替这些问题的解决。

## 10. 固定证据身份

所有下列链接均固定到同一 head。48 个文本对象包括四个主 README，paired 的 AUDIT 与 active README/REVIEW/AUDIT_UPDATE，相关动力学/学习/原生文档，两套 credit 的模型/fit/执行/汇总，liquidity 的 build/receipt/validation/replay，概率几何与公开 binding。没有追溯全项目历史“从未使用”这一无限否定命题。

关键实现 blob：correlated/model `5d72eda19e836643dc728aefceed1e8f66a580de`；renewing/renewal `31ea0139472500777be1c0842a1468a7ced9700e`；active/maturity `1f42ad95ed9ee65363486d1e85c705d3c09c439a`；active/learn.hepta `89bbf80ef989e9f197f1aa12aba5052c52cfcc59`；liquidity/build `bf6e66720c7f2614f94e766b83c46bba574d710e`；probability/polytope `77cfeed379309f8ed54429f28acfd2e160cc6c77`；public_binding/verify `f964ed40f25c083fb22738d5f47b21c656bacf5d`。

[CM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/correlated_credit_20261225/model.py
[CF]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/correlated_credit_20261225/fit.py
[CS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/correlated_credit_20261225/validated_cpu/SUMMARY_CPU.json
[CR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/correlated_credit_20261225/RESULTS_ZH.md
[CE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/correlated_credit_20261225/validated_cpu/EXECUTION_CPU.json
[RM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/renewing_credit_20261225/renewal.py
[RF]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/renewing_credit_20261225/fit.py
[RS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/renewing_credit_20261225/validated_cpu/SUMMARY_CPU.json
[RR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/renewing_credit_20261225/RESULTS_ZH.md
[RE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/renewing_credit_20261225/validated_cpu/EXECUTION_CPU.json
[P]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/README.md
[AR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/REVIEW_ZH.md
[PP]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/paired.py
[PF]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/feedback.py
[MP]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/maturity.py
[M]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/MATURITY_ZH.md
[FX]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/first_exit.py
[RO]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/ROBUST_ZH.md
[O]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/OPTION_ZH.md
[OR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/OPTION_RESULTS_ZH.md
[LG]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/LONGER_ZH.md
[QL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/quote_labels.py
[QS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/quote_summary.json
[Q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/QUOTE_ZH.md
[QR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/quote_replay.json
[LE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/local_edit.py
[GW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/guarded_write.py
[WP]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/probability_write_20261225/PROOF_ZH.md
[WC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/probability_write_20261225/polytope.py
[HN]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/NATIVE_ZH.md
[HF]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/native.json
[HL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/LEARNED_ZH.md
[HC]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/learn.hepta
[HR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/learned.json
[HE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/paired_renewal_20261225/active/NATIVE_EDIT_ZH.md
[B]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/public_binding_20261225/README.md
[BV]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/public_binding_20261225/verify.py
[BE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/public_binding_20261225/EVIDENCE.json
[L]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/liquidity_limit_20261225/README.md
[LB]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/liquidity_limit_20261225/build.py
[LV]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5bc758296329b443fce90f6ecb058b0830dc2d6/tools/hcsn/liquidity_limit_20261225/VALIDATION.json
