# STEP600 两输出 q+ 实际选中路径：A 组源码合同

本组仅 SOURCE ONLY。只做原件读取、机械复制、AST 和字节身份核对；未导入 Torch/NumPy/候选，未解 NPZ、生成随机数或运行模型。后继输入/运行时闭包、独立保存值比较及实际 Owner 外层须另交根审阅后冻结发布。本组不是执行许可，也不声称当前真实四模态已完成。

## 1. 接线到已有模型

固定 `JointLowCost` 参考 `model.py` SHA `a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891`；种子 7103、8207、9301 的已训练 STEP600，不重训。旧 `FrozenGenerator` NumPy/greedy 路径不是本轮执行接口。

加载/参数复核沿已读 `model_bridge.py` 的 STEP600 全参数、mean/scale/cost buffer 检查；标准坐标 actor 为 `((feature-mean)/scale) @ alpha + beta`，不替换成另一种浮点次序的 raw weight/bias 点积。

baseline 的 c=0；edited 的 c 依次为 -10/-8/-8。唯一两元素编辑严格沿原 `alpha[90,2] += c*scale[90]`、`beta[2] += c*mean[90]`，执行前后保存原参数身份并恢复。其理想代数效果是 post-T 的 I logit 平移 c；实际 F64 的其他状态字差不得隐去。

feature 的前 90 项为 h(16)、onehot(10)、当前 image(64)；90/91 为 used_T/used_I，92 为 `(18000-spent)/18000`，93 为当前所交 token 的概率，94/95 为最大概率及前两名差。状态中没有 label、target、最终回报、旧全树或随机生成器内部状态。

`run_path` 只收到 model、单行 x、seed/id/arm、空记录和预声明见证类型；函数既不接收也不读取保存的叶数组或 target。它调用原 `draft/context/features/mlp/linear`，从不调用 `tree/action_probabilities/objective`。原 draft 构造十个 token 编号与图像 expand 视图，但只执行四个基础 Linear；未执行十个 refinement。

本推理策略没有 critic 调用，也不依赖离线 oracle reward 来做当前动作。c 是之前已经固定的实验 arm，不由本轮输入、未执行分支或终态结果重新选择。checkpoint 解码若覆盖 critic/optimizer 数组，其实际解码成本另计，不能写成这些数组从未被读取；这不赋予它们参与推理的接口。

每行仅执行已抽中的 T 或 I；同一 refinement 最多一次。STOP 支付实际 actor 288 MAC 后直接返回当前 token/image；两 refinement 都用过则按原成本合同终止，不再调用第三个 actor。TI 用 T 抽得的新 token 生成图像；IT 保留 I 已生成的图像，再用该图像执行 T。

## 2. 概率和实际随机程序

固定已资格 `positive_midpoint.py` SHA `5d63ea86794c2b275af42c926128bd20e25a400a7440605fa4aa17e62fa74ed8`，Q=2^52；编表只接收这次真实调用返回的完整 binary64 概率向量，逐正支持保留至少一个 cell。

自然路径使用 `PCG64(SeedSequence([20261222,1,seed,input_id]))`，每访问一个节点调用一次 `random_raw()`，以 `raw_u64 >> 12` 取 cell；同一路径不复用 cell。baseline/edited 对相同 seed/id 从同一初始流开始，分支不同时只是一种明确的共同随机数耦合，不声称每个语义节点仍成对相同。

每次记录完整概率字、编表 weights/counts/boundaries/work、原 raw64、cell、选择、PRNG 首末状态。PRNG 状态只供事后审计，不能进入 actor/gate。有限固定种子的程序不被说成相对于暴露全部 seed 的信息集仍独立随机。

q+ 是本次 binary64 向量精确比例归一化 P* 的有限格近似，不是原 P 的逐字等价。单行 Torch 运算与旧批量导出可能产生浮点差异；后继比较必须同时保存概率/图像差、q+ counts 差及相同 cell 下的选择差，不能以浮点容差宣称离散律完全相同。

## 3. 真实调用与成本边界

`CostTrace` 拦截这个实际模型实例的 `linear`，并在真正执行标准坐标 actor `@` 的位置记录输入/权重/输出形状及返回状态；finally 恢复原方法。所有调用仅一行：基础 128×32、32×16、16×10、16×64 共 5792；T 为 90×32+32×10=3200；I 为 90×32+32×64=4928；actor 为 96×3=288。

完整返回后检查实际层序与逐调用和：STOP=6080、T=9568、TI=14496、I=11296、IT=14496。所有合法菜单按原 used 标志，事前同时预留本次 actor、可能的 refinement 和下一次 STOP 决策；18000 预算足以覆盖这些原菜单，不靠移除高成本动作改变策略。

MAC 是真实已返回 dense 调用的逻辑乘加量，不是 CPU 指令数、FLOPs、所有非线性成本或墙钟提速。失败调用另记 attempted nominal MAC 和 returned=false，不能把它全部当作已完成计算。q+ 大整数编表、随机数、normalization/softmax、状态构造、复制和记录的成本属于实际路径时间；组件计时只包其明确函数段。

`run_path` 总窗口从入参检查之前到 finally 末段，包含种子构造、全部状态/随机/检查/记录开销；checkpoint 解码与文件 I/O 在后继 worker 另计。它是带完整审计记录的 CPU 路径，不是无记录生产推理延迟。

## 4. 预声明最小真实执行范围（尚未执行）

固定已适配官方 MNIST `prepared_v2/inputs.npz` 的行 0..31，不依据结果选样；每 seed 的 baseline/edited 各 32 自然路径，共 192。它们是既有 cross-domain 输入的有限原型，不是新 IID holdout 或 10000 行重评分。

另在同一文件行 0 对三 seed×两 arm 各做五个定向 q+ cell 见证，共 30。draft token 固定 0，T 后 token 固定 1；各动作由已声明 route 决定，cell 取该类别的第一个合法整数。若该类别实际 count=0，首失败退出，不能改 token/重抽直到命中。见证仍执行真实已训练模型，仅验证完整路径和费用；它们不是自然抽样覆盖或质量估计。

总计划 222 路径：每 seed 先 baseline 的五见证与 32 自然路径，再 edited 的同顺序。30 见证恰有 102 编表/选择、54 actor、18 T、18 I、246 Linear 和 335616 MAC；自然路径最多 768 编表/原 raw64、384 actor、192 T、192 I、1920 Linear、2783232 MAC。合计最多 870 编表、768 原 raw64、438 actor、210 T、210 I、2166 Linear、3118848 MAC。未使用的预算不补跑。

见证和自然结果分别报告，五路线自然覆盖只报告实际观察；不为凑覆盖增加样本。新自然单个回报不被冒称每输入 CE5 的无偏估计；本轮不以 192 单轨迹证明旧全叶 CE 改进。

## 5. 后继 B 组必须闭合的门

B 组才加载固定 input/target/model，并在路径返回后读取对应已保存第一批节点/image。评分仍为 `G=1{token=label}*(1-weighted_MSE)`，权重 `1+3*target`，`R=G-5e-6*actual_MAC`；目标不可反向进入 run_path。

保存值参考只读三份原 `BATCH_00000.npz`，不重新执行全树。概率容差与原界同为 2e-13、图像绝对差 2e-11，字差及 counts/选择差无论是否在容差内都保存。超过容差直接拒绝语义一致性；没有结果前不预称通过。

完整 source/reference/input/runtime 首末身份、固定请求、输出文件上限、实际外层/子进程退出、日志失败锁存和 Owner 收尾在 B/C 另行给出。现有原件、旧 q52 缺失 mask、c_accept=0、HIA UNKNOWN 均不修改。
