# HeteroFusion：固定源码、梯度路径、可导出产物与适用边界

状态：`SOURCE_ONLY_INDEPENDENT_REVIEW`。本审查固定 `ECNU-ICALK/HeteroFusion@cdc69604c4fdc282b638f8149023925bede3e66c`，完整阅读九份指定文件；未导入或执行作者代码，未运行 Torch、模型、数据集、GPU、基准或项目测试。论文只阅读下述官方范围，不把摘要或选段记为全文复核。所有“实际”源码结论均指这个固定版本和这九份文件，不代表整个仓库、依赖库版本或论文结果已经复现。

## 1. 结论与精确范围

HeteroFusion 的公开路径实现了“读异构来源的 LoRA 参数，以有标签回放数据训练融合算子，导出目标骨干上的一个 LoRA”。冻结目标骨干参数和原适配器，不等于没有反向传播：优化梯度明确穿过临时补丁后的目标模型，回到融合网络和组缩放参数。它在部署时移除源专家和融合网络的结构依据成立；这不构成融合训练总成本很低、无需旧专家训练、任意不同 rank 都可直接融合或知识无损保持的证明。[H04、H07、H08]

九源索引和逐字节身份在 `SOURCE_INDEX.json`。来源是 root 已获取的 `SOURCE_IDENTITIES.part0.json` 的全部八项以及 part1 的第一项。本审查独立重算 size、SHA256 和 Git blob，保持原获取索引的 `ACQUIRED_NOT_YET_READ` 状态不动，以自己的 `FULL_FILE_READ` 记录表达本次范围。

| ID | 固定源 | 本次阅读 |
|---|---|---|
| H01 | `README.md` | 全部 294 行 |
| H02 | `RELEASE_NOTES.md` | 全部 39 行 |
| H03 | `docs/REPRODUCE.md` | 全部 175 行 |
| H04 | `main.py` | 全部 181 行 |
| H05 | `data.py` | 全部 128 行 |
| H06 | `src/losses.py` | 全部 37 行 |
| H07 | `src/model.py` | 全部 124 行 |
| H08 | `src/trainer.py` | 全部 548 行 |
| H09 | `configs/heterofusion/paper_experiments/single_source_qwen_to_llama/llama_target_mit_movie.yaml` | 全部 51 行 |

固定代码入口：[model.py](https://github.com/ECNU-ICALK/HeteroFusion/blob/cdc69604c4fdc282b638f8149023925bede3e66c/src/model.py)、[trainer.py](https://github.com/ECNU-ICALK/HeteroFusion/blob/cdc69604c4fdc282b638f8149023925bede3e66c/src/trainer.py)、[main.py](https://github.com/ECNU-ICALK/HeteroFusion/blob/cdc69604c4fdc282b638f8149023925bede3e66c/main.py)。

官方论文：[ACL proceedings PDF](https://aclanthology.org/2026.emnlp-main.939.pdf)。本次阅读 §3.1–3.4、§4.1 的实现段、Appendix A 的界和 Appendix B（含资源段）；检索输出还带出相邻文字，未对全部结果表、其余附录或参考文献作全面语义审查。保存检索范围元数据，未声称取得完整 PDF 实体的 SHA。

## 2. 真实调用链及训练变量

`main.run_pipeline` 先用 `AutoModelForCausalLM.from_pretrained` 加载目标骨干，指定 bfloat16 和 `device_map="auto"`；随后加载目标 LoRA，调用 `PeftModel.from_pretrained(..., is_trainable=False, adapter_name="default")`，设置 `eval()`、启用 gradient-checkpointing 选项及输入梯度。它没有在这里加载源骨干进行推理。源路径进入 trainer 的 `_load_adapter_state`，读取 safetensors 或 bin 参数。[H04:101–139、152–166；H08:91–104、153–158]

Trainer 按目标模块类型及目标 rank 建组；每个活跃组持有 `HeteroFusionTransferNet` 和一个独立 `nn.Parameter` 标量 alpha。`AdamW` 参数表仅由这些融合网络参数和 alpha 构成，不包含原目标骨干或原 LoRA 参数。默认 `b_only` 保留原 A，只用 `B + alpha * delta_B` 临时替换 B。另有 `a_only`、`ab_joint` 两个显式模式，因此“所有配置都固定 A”不是这个代码的合同。[H08:69–83、113–149、426–444]

每个 minibatch 的连通路径是：固定的目标/源块输入 → 可训练 encoder/attention/decoder → 临时 A/B 张量 → 目标模型 `outputs.loss` → 加上 RDM → `loss.backward()` → AdamW/scheduler。每步都会重新预测补丁；参数块本身不变也不能消除融合网络训练过程中这些前向。[H08:379–474]

`WeightPatcher` 删除模块原 weight 属性、赋入有计算图的 Tensor，退出时恢复原 Parameter。`loss.backward()` 的确位于 context 退出之后。普通 autograd 已经记录前向张量，恢复 Python 属性本身不等于切断此前计算图；不能仅凭这两行顺序断言“没有梯度”。同时，若某个实际依赖后端在 backward 期间重新调用模块并读取已恢复的属性，重算正确性需要另核。当前九源没有锁定 Transformers/PEFT 后端实现，而且 main 保持 `eval()`，没有后续 `train()`；本审查不把条件性的 checkpoint 重算风险升级为已发生故障。[H04:125–134；H08:14–47、449–457]

冻结权重仍可能需要对中间激活求导，才能求融合补丁的梯度。这里 `eval()` 是模块运行模式，不是 `no_grad()`。相比训练全部目标权重，可少存储其参数梯度/优化器状态，但不能从此推得省去目标模型 backward 或达到某个训练加速比例。

## 3. 异构映射实际允许什么

### 3.1 层数、宽度与名字

`_build_layer_pairs` 根据各模型最大 `layers.<index>.` 加一所得层数选择 `tail`、`head`/`naive` 或 `uniform` 映射。默认 tail 对齐末端的重叠层；`keep_count` 限在至少一层、至多 overlap。因此 `transfer_ratio=0` 并不代表禁用全部转移，而仍选择一层；这是具体 API 语义，不是论文默认 ratio=1 的失败。[H08:238–269]

目标 LoRA B 的层后缀构造源搜索字符串，使用 `next` 选第一个包含该字符串的 key；相应 A 必须存在，且目标运行时模块必须能解析，才纳入组。角色依据模块命名与结构后缀，不是从运行行为推导出的功能等价关系。未匹配模块跳过，导出时原目标状态会保留。不能把这种静态结构对应称为任意语言模型、任意算子或任意 Cell 间的语义对齐证明。[H08:277–368、535–538]

宽度差异通过把 A 转置和 B 的行维补零到 4096 的整数倍处理，重建时再裁回目标原始行数。不同 token 数允许 batched `stack` 失败后转逐模块分支。这个 fallback 只解决跨模块长度差异，不能修复单个源块的末维不兼容。[H08:166–173、183–235、426–440]

### 3.2 不同 rank 没有被自动对齐

组 rank 来自目标 `tB.shape[1]`。目标网络的 LayerNorm/线性层输入宽度固定为 `4096 * r_target`，gate 的输入宽度为 `r_target`。源块保持其自身 `r_source`，这里只 pad 行，不 pad/project rank。[H07:10–27；H08:166–173、201–211、334–335]

因此，单源 `r_source != r_target` 时，源 flat 的末维是 `4096*r_source`，不能被目标 rank 的 LayerNorm 正常接收。多源 rank 不同还可能先在 `torch.cat` 处失败。这是由形状可直接复核的条件式不兼容；九源未发现把所有异构 rank 变为统一 rank 的路径。论文实验同 rank 的范围与此兼容，不能用“heterogeneous”一词替代 rank 接口检查。

同样，position embedding 的上限约束的是每个模块拼接后的块 token 数，非原语言 token 长度。源 token 数是各匹配源的 A/B 块数之和。超过配置最大位置、或者 embed_dim 不能整除 num_heads 时，这九源没有提前校验或另一通用降级路径，分别会进入 embedding/view 的形状要求。[H07:49–70、103–115]

### 3.3 因子表示不等于函数身份

低秩更新满足 `(B S)(S^-1 A)=BA`，其中 S 可逆。代码却分别读取 A、B 的 block 值与各自 singular values，再通过可训练投影、gate 和位置编码；没有先规范化这个 gauge。简单令 `B=diag(2,1), A=I, S=diag(1/2,1)`，则 `B'=I, A'=diag(2,1)`，完整乘积相同，A/B 的描述符分配不同。当前结构未保证两种输入得到相同融合补丁。[H07:32–47、108–118；H08:192–208]

这不是声称每组训练权重都必然产生不同输出：例如零初始化的末层 decoder 起初就会给零 delta。严谨结论是实现没有建立对所有等价因子分解的函数不变性，不能把适配器文件或谱描述符当作已经完成跨网络功能对齐的证明。源顺序还参与拼接位置编码，交换源列表也未被实现为强制不变操作。

## 4. B-only 的可证明局部容量边界

对于单层固定目标 `A ∈ R^(r×d)`，任何预测补丁都形如 `D A`，其中 `D=alpha*delta_B`。因此每一行都在 `row(A)`。若想实现理想局部变化 T，最好的 Frobenius 残差为

`min_D ||T - D A||_F² = ||T(I-P_A)||_F²`，

这里 `P_A=A^T(AA^T)^-1 A` 适用于 A 满行秩；一般用 Moore–Penrose 伪逆得 `P_A=A^+ A`。证明是把每行 T 分解到 row(A) 与其正交补；所有 D A 在第一部分，正交补无法被这种更新消除。A 的秩低于 r 时可达子空间更小。

例如 `A=[1,0]`、`T=[0,1]`，任何 D A 都是 `[d,0]`，损失 `d²+1` 的下界为 1。融合网络再大，也不能改变这个单层固定 basis 的线性代数事实。这个命题不限制多层非线性网络通过其他层补偿，不证明整个模型不可能学会某项任务。`a_only`/`ab_joint` 也不满足同一个固定-A前提。[H08:69–83、426–444]

对单层扰动的通常范数界 `||alpha*delta_B*A||_F ≤ |alpha| ||delta_B||_F ||A||_2` 仅控制幅度；代码 alpha 是无约束可学习标量，decoder 更新也没有强制范数上限。即使加入幅度上限，小变化仍可能改变接近边界的 argmax。因此范数界、谱门和 RDM 均不能替代相对原模型的效用/保持测量，更不能成为 Hepta 的当前授权、采用或贡献奖励凭据。

## 5. 导出是真的，但“完整自包含模型”应准确命名

`train()` 真实调用 `_save_merged_lora`。后者在 `torch.no_grad()` 下再次运行融合网络，取回目标原 A/B，按 update mode 加入最终 delta；写入标准命名的 A/B key，复制 untouched target entries，保存 `adapter_model.safetensors`，并调用目标 PEFT config 的 `save_pretrained`。这是实际产物调用，不是 README 的空承诺。[H08:474–544]

此输出是目标骨干适用的适配器包，不含目标骨干完整权重，也没有在这九源调用 `merge_and_unload` 把适配器折叠成整个模型。它可以在部署时不再执行 HyperNet、源适配器或源骨干；仍需要匹配的目标骨干、tokenizer、PEFT 解释和相应配置。`main` 下一 task 将这个输出当作新的 target adapter，确有串行使用路径。[H04:168–175]

导出没有在已读路径上重新加载产物、验证与临时训练补丁的数值一致性、跑独立 heldout/retention gate 或记录权重内容身份。外部评价工具在 README/RELEASE_NOTES 被列为单独流程，但未列入这次九源全文范围。因此本次既不否认外部评价存在，也不把保存成功当成已验证能力改善。

## 6. 参数与成本：逐源可核账本

配置 H09 叫 `single_source_transfer`，实际列出五个 Qwen 来源适配器和六个任务数据项。“single”在这里不能读成只有一个 adapter 文件。`data.py` 用目标 tokenizer 的 SFT 路径加载数据，提供 input_ids、attention_mask、labels；replay 的 `all` 直接使用完整所指定子集，不在线生成教师答案。它不提供数据来源真实性、去重或训练/测试不交叉的内容级验证。[H05:10–23、48–60、62–128；H09:11–51]

### 6.1 参数静态计数

按 H07、H09 的 `block=4096, r=8, e=1024, maxpos=4096`，每组融合网络的可训练参数可直接按层形状相加，无须导入 Torch：

| 部件 | 参数数 |
|---|---:|
| 输入 LayerNorm | 65,536 |
| 两个行/列投影 Linear | 67,110,912 |
| gate 两层 Linear | 265,472 |
| fusion LayerNorm | 2,048 |
| position embedding | 4,194,304 |
| Q/K/V/out 四个 Linear | 4,198,400 |
| decoder 两个 Linear | 34,636,800 |
| 每组网络合计 | 110,473,472 |

七组加七个 alpha 为 `7*110,473,472+7 = 773,314,311`。组数由实际匹配输入决定；这里只是七组条件下的静态构造数量，非实测内存或运行速度。源模型不前向，仍不代表融合网络参数很少。

### 6.2 不能省略的阶段

| 阶段 | 九源实际发生的工作 | 这次不能据此给出的保证 |
|---|---|---|
| 既有材料 | 读取目标骨干、目标和来源 adapters | 其预训练、SFT、数据制作免费或已经复现 |
| 准备 | tokenizer/data pipeline；adapter 读盘；分块、搬到 device、SVD values | 只算 AdamW 步数就是完整成本 |
| 每 minibatch | HyperNet 前向、目标模型前向/反向、RDM 随机目标/投影/排序 | 冻结 backbone 等于无 BP |
| optimizer | AdamW 与 scheduler；每组 alpha | 参数梯度/optimizer state 成本为零 |
| 导出 | 再算 HyperNet、拷贝并保存适配器 | 导出即通过保持或任务收益门 |
| 评价与部署 | 此九源外另列 GENOME evaluator | 当前已测端到端 latency、所有知识保持 |

官方 Appendix B 的特定 MIT-Movie 配置报告 1,800 回放例、三轮 5,400 example-steps/约675 optimizer steps；七组上述参数，8张 A100-80GB 上融合1,801秒。该节还明确在此之前分别训练专家及目标 anchor，r=8、LoRA alpha=16、三轮。这里仅保留作者口径，不把它当本次测量或全生命周期总价；其权重预训练、专家构造、评价与环境准备不能从一个融合时长中抹掉。论文也明确范数界不证明语义有用性。[官方 PDF Appendix A–B]

在九源范围，`main.py` 没有包住整个管线的计时器，trainer 使用 tqdm，没有显式统一 wall/GPU 同步计时、峰值资源统计或包含准备/保存/评价的成本回执。因此无法从当前代码独立复算论文1,801秒包括哪些子阶段。也没有实际教师在线 query 的调用；先前来源专家和数据的形成成本属于外部材料账，不应假定不存在。

## 7. 两个确切的配置条件边界

### 7.1 非整除梯度累积

`total_optim_steps` 按 `epochs*len(dataloader)//accum_steps` 设置，但实际 step 条件使用每个 epoch 重置的 `step`。没有 epoch 末或全部结束时 flush；`zero_grad` 在训练开始及每次实际 optimizer step 后执行。[H08:141–149、375–380、457–474]

令每轮 minibatch 数 `m=10`、累积 `a=8`、两轮。第一轮第8个 minibatch 更新一次，尾部2份梯度留到下一轮；第二轮第8个 minibatch 更新时含10份梯度，每份仍除8；最后2份未更新就导出。这个输入条件由控制流直接推出，无需运行作者代码。更一般实际步数是 `epochs*floor(m/a)`，并不恒等于 scheduler 的 `floor(epochs*m/a)`。当前默认论文口径的 `m=1800,a=8` 整除，不触发此边界；不能把它记成默认实验的已执行失败。

如果未来复用，这应成为明确控制测试：整除、跨 epoch 尾部、最终 flush 的语义先定，再测真实参数步数；本审查没有修改作者实现。

### 7.2 多任务复用 cache 的身份范围

`main` 跨任务共享 `global_lpka_cache`。缓存键是 `prefix + module_type + rank`；命中时直接复用已有 HyperNet，不重新构造 embed_dim、num_heads、max_pos_embeddings、mu_gate；alpha 与 optimizer 则重新创建。因而后任务只改变配置中的这些构造项，并不会更新已缓存网络对应属性。这可从两任务、相同 key、不同 mu_gate 的配置直接验证；本次未运行。默认单任务配置不触发。[H04:99、112–165；H08:108–139]

这可能是有意跨任务继承已学融合网络，不必一律称 bug。但对实验身份和预算，应记录实际复用网络配置与状态，不能只凭本轮 YAML 声称新 gate 或新网络形状已生效。后任务回放保持也不是之前能力保持的数学保证。

## 8. 对 Hepta 可以复用和仍需补的部分

可以复用的结构是：先明确目标操作空间，再在同用途的有限模块上形成候选；保留原始目标作为独立比较对象；把昂贵的候选生成与最终部署产物分开；利用固定 basis 限制一个局部变化的可达空间。结构映射、rank、source 顺序、因子规范、数据划分及版本都应进候选身份，而不是仅保存一个新 digest。

不能直接迁移的保证包括：跨来源命名对应即功能等价；谱门即许可或“可信”来源；B-only 即无遗忘；融合网络训练时的目标 loss 即独立效用；导出 adapter 即 Hepta HMCELL3/Q24 格式或链上可采用的候选；来源白盒参数可见即其训练、版权、当前 source 用途或奖励权威已满足。HeteroFusion 的 replay-based BP 路径与 Hepta 当前无 BP ridge/dual profile 是不同候选形成机制；部署端简化也不回答两者同预算训练谁更快。

本审查不新增任何无 caller 的接口，不修改共识、经济、奖励或生产桥接，也不将论文效果当成 Hepta 原生资格。下一有意义的验证应针对一个明确的模块/数据/profile，比较相对原模型的独立收益与保持，计入全部准备、训练、评价和部署成本。

## 9. 范围保留

未读取或执行：全部其余配置、实际 base/adapter 权重、数据实体及划分证明、外部 GENOME evaluator、vendored LLaMA-Factory 全体、锁定的 Transformers/PEFT/Torch 后端、作者训练日志、最终产物和任何真实 GPU 运行。全部九源的全文阅读不等于整个仓库或论文复现完成。

本报告的单层容量、因子 gauge、参数计数、非整除累积及缓存配置推导是独立静态分析；没有以自造 toy 运行代替作者实验，没有第三方代码执行结果。
