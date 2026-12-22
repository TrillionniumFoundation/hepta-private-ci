# 下一版可行性恢复：源级推导，当前 24-slot J1 不变

## 一、当前冻结生成器的障碍已可证明

完整实际 audit 中，8 context × 72 个非 root-STOP 叶的文字质量全部高于各自 raw；图像、音频、视频则各自全部严格低于 raw。不是只有平均值失败。令 δ_cm=raw_quality−max_nonSTOP_quality>0；保留原四个 refinement action 各至少 1/16，则 p_STOP≤3/4，因此
E[q_m]≤p_STOP*q_raw+(1−p_STOP)*(q_raw−δ_cm)≤q_raw−δ_cm/4。
故固定这棵生成器树、仅改 actor，无法修复三个数值模态的 floors。该结论不外推为全共享 θ 球不可行。完整 24 个精确亏损界已封证。

## 二、保留输出的 forward process

令 M 为只读输入/请求/cache/原合法媒体引用，B_t 为当前公开 portfolio。选择 m 后，保留既有 action-dependent pre-control：
h_minus=Control(h_t,m,Obs(M,B_t),remaining)；
z_m=Head_m(h_minus,private_innovation)。
未选 j≠m 直接保留原 artifact 引用；被选数值模态在真实解码坐标更新
y_new=(1−α)*y_current+α*z_m，0≤α≤1。
初始 y_current=raw。α=0 必须直接复用 bytes，不能以 decode→re-encode 冒充恒等。文字采用合法 UTF-8 的 copy/edit 或既有 decoder 路线，不做像素式连续插值。提交后，再以所有实际公开输出反馈更新共享 h；私有 innovation 只能经提交输出或明确公开的决策信息进入后继状态。

这样保留跨模态 coupling：未来任意模态仍依赖共享 h、全部当前输出及 M；不再强迫每次动作覆盖另外三份已完成输出。需实际干预验证动作效果，不能用 nonce 假装生成差异。零 residual 可能让 ±innovation 公共历史重合，必须重新合并条件类并累计完整物理质量，不能沿用旧 64 个 distinct child classes。

音频特别注意：原 emit 用 round(32767*v)，decode 支持 signed-16 全范围，feedback 却除以 32768。feedback 不是可逆序列化表示；旧 -32768 不能由该 float emit 生成。正 residual 应在原生 PCM/RGB 坐标明确定义舍入及完整范围，以固定的新 residual serializer 复用旧格式、decode 和 quality 门。零分支直接复用 bytes。不能把 clipping 到 [-32767,32767] 对含 -32768 的 target 称为无损。

## 三、可构造的保证与任意生成的区别

本批是四模态 corruption-restoration，四个 raw artifact 已合法。全部步骤恒等时每叶 Y_T,m=x_m，所以每个 C_cmℓ=E_ℓ[q_m]−q_m(raw)=0：96 TRAIN 门、现有 EVAL8 对应的 96 门均取等号，与 actor law 无关。

沿用全部 λ={1,1/2,1/4} 及费用 {10,25,39}/64，16 raw context × 3价 × 3深度全部净值与 Q32 在 [0,1]。最小在 P22_105、λ1、depth2：
29073915169506197/290262211430400000 ≈ 0.10016431359160106；
Q32=430202451/4294967296。
原 local CE 和 cubic inverse 保持定义域，故恒等锚不受原 NDU 域阻断。它不保证新实现 control-distinct、非平凡改进、冷重放或 NDU 提升；no-op 仍收费，原价 free STOP 负控制仍在。

一般 input→requested-output 没有该保证。输入图像不等于已有合法目标文字；缺失模态不能假定 raw floor，更不能拿 target 作 skip。输入存在、输出请求、输出完成须分成三个 mask。四模态全缺失、每次只创建一个、期限两次，完成四份在计数上就不可能；需要初始联合创建、足够期限或多创建动作。STOP 合法菜单必须相应改变，原固定全五动作 continuous/fine64 门不能直接复用。

若 target 恰为合法输入 x，任何改变解码内容的 y 都增加 SSE/编辑距离；随机以正概率改动也会降低期望质量。因此 target-free 非平凡更新不可能对所有隐藏 target 无假设地保证不降。若 critic 有覆盖全部可达状态的真实统一增益误差 |g−g_hat|≤ε，g_hat−ε≥0 才足以保证；两次 quality 预测各误差 ε 则差值需 2ε。当前没有这样的证书。

训练可以用 target 计算 loss、训练 critic、以及完整 target-free 树生成后的 checkpoint 接纳。不得将真实 q(target) 比较放进 forward 的逐步提交。在线只允许输入、请求、公开历史、输出和预算；训练每例 multiplier 不是部署时隐藏 ID/target 查表。

## 四、h16 不等于任务充分状态

当前 initial 将每个 768 维 embedding 经 4×768 矩阵和 tanh 压成 4 维，拼成 h16；head 从 h16 仿射生成完整媒体，数值头再 tanh。flow 读取 h、动作、平均后 16 维反馈、预算和 mask；把完整 bytes 放在历史摘要用于分组，不等于网络可以查询它。

若 encoder 是任务/控制充分统计量，即给定编码及公开状态后，未来奖励与观测分布对原输入/历史条件独立，才可把压缩状态作为原控制问题的充分 state。当前没有这一证明。实数下每个 4×768 初始映射的核维数至少 764，不能保证保留任意任务信息；这不是本 16 个样本已有碰撞的证明。内部递推是 Markov 也不等于对原任务充分。

下一版应保留只读 M：请求、原输入引用、各模态 cache，必要时局部/token memory；动态 h 可更新，但原证据可以再次查询。cross-attention 是查询实现之一，不是充分性定理；四个 pooled 768 向量也未被证明对任意请求足够。最小恢复实验先用现有权重和 raw/current 保留，隔离覆盖输出的问题；一般生成需要适当条件 decoder。新增 attention/critic/head 参数必须独立登记原点、参数域和资源，不能暗中归入旧 827123-word 球。

## 五、全局 NDU 与全部 96 约束

优化问题仍是 max_θ J_λ(θ)，subject to C_i(θ)≥0（8 context×4 mode×3 law），同时满足原球、完整输出、payoff 域及真实控制门。J 是递归全局 NDU，不是四个 utility 的和。

下一版首选可行性优先：V∞=max_i[-C_i/s_i]_+，V2=Σ_i[-C_i/s_i]_+²，正尺度 s_i 预先固定。在不可行阶段按实际 (V∞,V2) 字典序下降推进，不同时强迫 NDU 增加；另保留独立已验证的可行锚。最终只能选全 96 门通过的 checkpoint。可行后再保持全部硬门，以实际 NDU 区间改善接纳。当前 J1 只有 eligible 且 utility 严格提高才 ACCEPT，部分可行性改善会 HOLD；本轮按原约定完成，不能中途改变。

恒等 α=0 是 fallback，不应成为固定零 gate 的唯一训练路径：乘在 residual 上的零 gate 使 head 对输出的梯度为零。要预先固定正 residual proposal，或另行登记可训练 gate/零输出残差层及参数预算。

可加入 primal-dual 提案。对最大化 C_i≥0，正确符号为
L=J_λ+Σ_i μ_i C_i，μ_i≥0；
θ_next=Project(θ+ηθ∇ proxy_L)；
μ_i_next=max(0, μ_i−ημ*C_i)。
违反 C_i<0 会增加该乘子；若用 C_i/s_i，L 和乘子更新都采用同一缩放。实际完整树的 C 更新乘子，soft proxy 只产生方向。

对原 local NDU，令 μv=Σp_i v_i，F=μv−Var(v)/4，U=h^{-1}(F)，h(u)=9u/8+u³/64，则
∂U/∂v_i=p_i[1−(v_i−μv)/2]/[9/8+3U²/64]。
在 [0,1] 上该导数非负，能递归用于代理提案；它不能越过 codec、量化 law、公共历史合并、冻结反馈的非光滑差异。无全局非凸最优或收敛保证。

数值 residual 的未量化 SSE 差为
2α e·d+α²||d||²，e=y−target，d=z−y。
e·d<0 时，0<α<−2e·d/||d||² 给出改善。完整 proposal 更差并不排除小 α 更好，但仅有 L(y)、L(z) 不能确定 e·d；本次 warm audit 没有保留所有新媒体 bytes，所以尚不能据此证明某个正 α 可行。后续可离线保存 ||d||²、e·d，绝不作为推理输入。
量化误差 η 最多额外增加 2||e+αd||||η||+||η||² 的 SSE；连续改善需覆盖余量。权威接纳仍是实际 bytes→旧 decode→有理数 96 门和 Q32/NDU，不能用连续代理代替。

## 六、最小下一实验建议（未登记、未派发）

1. 继续当前 24-slot 原实验。下一版本复用 θ7/θ0、实际 encoder cache、原媒体与固定 split。用当前 all-four baseline 作已知参照；新资格阶段预固定恒等控制、selected-only overwrite、selected-only residual 三路（例如数值 α=1/4 固定；文字规则另列），各做完整 TRAIN8。不得在 EVAL 上选择 α。
2. 固定 residual 路线，先做四个有界可行性 proposal，保存所有实际 violation 向量与完整候选。质量约束不含 λ，这一 restoration 阶段可供全部三价重评，避免按价格重复相同质量修复。
3. 获得非平凡实际可行候选后再做预算固定的 NDU/乘子提案；保持全部三价报告和原价 free STOP 负控制。预算内没有非平凡可行点就报告这个事实和恒等锚，不放松原球、quality 或费用来制造通过。
4. TRAIN 锁定后独立 EVAL 与冷重放，完整保留实际媒体并重算。既有历史接触及已知文字重合如实披露，不称全新独立 heldout。

若保持完整 73 叶物理枚举、不做 dedup，正 residual 每次只计算一个 head，理论每 context 为 initial1/policy9/pre36/post72/head72，共 190 model-method（原实际406）；emit72、decode76（含4 raw），原为288/292。若每次汇总全部四模态，feedback 仍292。右侧是设计账而非已测性能；零分支和缓存需另记 attempted/completed，不能因 alias 删概率质量。拒绝候选也计资源。复用 cache 的新增 foundation encoder=0，fusion 反传单独计。

参考费用10/25/39先保持；更少调用不自动等于新 CPU 价格。任何重新定价须另立契约、全量报告，不能冒充原目标成功。

可构造：未选输出 bytes 不变、合法 raw 恒等质量等式、该数据/价格的 NDU 域、冻结当前生成器的 actor-only 不可行。
仍待实际：非零残差质量、原球内非平凡可行点、真实控制/耦合、代理方向效果、量化/资源/冷重放、EVAL。
需额外假设或新任务：critic 的统一误差保障、无锚首次生成、任务充分 memory、语义一致性与真实资源价格、全局最优性。

## 可复算证据

- 本次精确 checker 3d9acb55cc94f58305f8686d9a0859b12a90cbd7，7776 B，SHA256 f8aeea67699ff7e587b7a072a68b7398aa40e41469a9390a456ec988d8113c70。
- result 8fb6bb0d5686fe0d8a50374078181fe9dff24b79，80903 B，SHA256 ed70c6917e0c6c0adcf991671c10326331484648643d79b32006dd1b639acd55。11763 项 BigInt 检查；完整24个亏损界与16×3×3域条目。没有模型执行。
- inputs map 466781a306cb19bf99c273e42911af15914c06cc；签名 deriveResidualAnchor(inputs,I)；I helper ecfc9c63df9f85c23432d86c4249f37f9a4b88d6。输入全部为普通 Git 的完整原文。
- 原 actual audit 06f4deacaddc42f9ad09a319941e32f14d1cef00；raw质量证书 4946c4e75e1610fa5ba10e2afbb22fcb1a36cced；原实际独立验收 8986658db08eec984e88b15579171593155f3ab7。
- core 7df2baa1e8daac7fb930845b40462c78b96fcb2e（build_tree/control/score_tree/train_step）；model 281650ab9c84f747bf87d44b771c5837e12ae51b（initial/advance/head/policy）；codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97（emit/decode/quality/feedback）；NDU 496220f29ebef58f818ae9a0331ce38c8f664295（law_rows/local/recursive）。
- policy_geometry_r20 独立复核了 actor-only 不等式与恒等质量等式；其短 peer 未复算各 fraction。本次固定数据计算由上述 checker 承担。

所有结果仅解释现有实际记录和下一版假设，不改变当前登记的24槽科学身份。
