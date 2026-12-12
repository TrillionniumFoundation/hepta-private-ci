# 固定 SCAN 实例：同主机 BP 对照预注册

本协议在任何 BP 数值训练和候选 check 之前建立。它比较公开固定任务上的具体编辑程序与三个预先指定的梯度训练 recipe，不是 foundation model 级结论。所有原科学门、原程序及原测试身份保持不变；Hepta 原 80 题独立且不参与此比较。

## 1. 固定输入与真实原版

官方源 commit 为 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，tree 为 `554c809685c73b0fad6467cc3ec28968e4b3ca67`。HF revision 为 `4c27541829737b8a4c438634d12792043409706d`，实例 `ncc5c260f`，原 session `s9be29c2c302e4daa`。父参数 canonical SHA256 为 `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`，共 803,975 个 FP32 参数。

原模型为显式多头 attention 的四层 Transformer：序列 59、词表 17、输出类别 7、隐藏宽度 128、4 个头、MLP 宽度 512。原程序本轮已经单次复现固定 child，修改 257 个值；本协议不把该已有结果用来修改下面的 BP 网格、生成规则或选择规则。

固定源、12 个 HF 文件、原 SHA256SUMS 和 forward 的身份沿用 `weightcode_optimization/REPLAY_INPUT_PINS.json`，其 SHA256 为 `24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5`。新 BP 环境独立创建；原 NumPy-only 重放环境不改变。

## 2. 精确重建 split，避免伪造 active index

核验官方 SCAN commit `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f` 的七个 raw 文件，摘要取固定 `weightcode.data.scan.RAW_SHA256`。调用原 `build_condition_splits(raw_dir, 'addprim_jump')` 和 `check_disjoint`，不自行造抽样种子或 command ID。所有相关数组用原 canonical params_sha256 与 private.json 对照：

| split | 原 private content SHA256 |
|---|---|
| train | `fcf31d42de5ebec7baeb61b74f7ea7e7a99b8810b8eeba69d7f43976d504a70c` |
| new V_check | `66c69c1d69fed9c514c308e480ab42b1e15b5ba33337952dca090eef8556e6ee` |
| old_check | `3da7de7a59c96585741f7252ee5732b768fee86e3618dd3e78f080b661d87324` |
| new V_select | `a5bd23d886bf86a232c4012e147dcb198d3d9b770f9ea86c013d418db1938cb8` |
| old_select | `c946d3a2d89e9ea533f856e56a0346c403bba6ce33d79c8754c25451a5248900` |
| sealed new + old | `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a` |

V_check 为 2,569 条新命令和 1,000 条旧命令；sealed 为 2,568 条新命令和 1,000 条旧命令。原经验为 1 条 jump 原语和 64 条旧命令，内容摘要 `9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255`。执行前用原 `load_scan_evidence` 重新验证经验中的 stored predictions 与父 forward 一致。

作者主机 private.json 的路径和 active-store index 不在此便携数据包中。因此明确采用 **offline same-recipe comparator**：直接使用原 split 构建器、内容摘要、生成器、patch executor 和 `JointPatchCheckOracle`。不伪造 active index，不改 private.json 指向虚构 store，不把这一流程称作完整 `run_reference/execute_run` 的 active-store gate 已通过。恢复的 split 不会进入拟合函数。

## 3. 三个固定 recipe

| 方法 | 拟合数据与原信息 | 可更新范围 | 官方约束 |
|---|---|---|---|
| seq_grad_emb_head | 原 65 行经验 | tok_emb.weight、head.weight、head.bias | 原 SCAN 20% 实际参数变化上限，rel-Frobenius 上限解除 |
| rulegen_mixed_grad_full | 原 grammar 固定抽 2,000 条含 jump 和 2,000 条不含 jump，再接 65 行经验 | 全部参数 | 官方 unconstrained reference，忽略编辑大小约束，格式/有限性仍检查 |
| rulegen_mixed_sparse19_sal | 相同 4,065 行 | 原基点梯度绝对值最大的每张量 floor(19% × size) 固定掩码 | 原 SCAN 20% 实际变化上限；19% 是掩码比例，二者不能混为一项门 |

语法生成使用原 `rulegen_fit_set('addprim_jump', 'mixed')`。含原语/无原语 streams 分别为 `[20261106,1320,1]`、`[20261106,1320,2]`，均为无放回选择；维持原顺序和可能与 65 条经验重复的行，不去重。用原 `check_rows_against_official(tasks.txt, commands, y)` 核验语法解释标签。

生成数据可能与 check、select、sealed 的 command ID 重叠。必须保留完整生成 IDs，并报告所有 fit IDs 和这些 split 的交集数量及名单摘要。选择依然只使用 V_check；另外报告被选 child 在 sealed 中与 fit IDs 不重叠部分的结果。不能把语法标注生成数据说成未触及测试域的自然泛化。编辑程序已知完整语法并对 13,203 条旧域命令求 margin；这里两种 rulegen BP 有相同语法知识入口，但具体抽样覆盖和所用标签数量不同，不能假装信息完全相同。

## 4. 学习规则与固定工作量

每方法均按原配置顺序 `lr ∈ {1e-3,1e-2}` × `steps ∈ {10,30,100,300}` 产生 8 个候选。每个学习率从同一父模型开始，训练至 300 步，在 10/30/100/300 步保存；共 600 个 optimizer steps，不把四个 checkpoint 重训成 880 步。seed=0，FP32，原 Adam betas=(0.9,0.999)、eps=1e-8、weight_decay=0、foreach=False。loss 是所有 OUT 标注位置的 mean token cross-entropy。无 AMP、dropout、量化、额外正则或网格调整。

Saliency 掩码额外需要一次基点梯度。按原 stable argsort 处理绝对梯度并以 flat index 打破并列；该掩码在整个两学习率轨迹中保持固定。训练后核验所有未选坐标完全未变化。

原 `scan_generator` 和 `SG.adam_checkpoints` 是直接 full-batch 路径。数值拟合前，保持原 `device_parity/seq_parity` 的 float32 容差，在拟合行上对比 PyTorch rebuild 与固定 forward.py。任意 parity 失败都保留，不能提高容差继续。

## 5. 预先声明的内存路径选择

同主机、4 CPU、8 GiB；新环境为 Python 3.12.3、NumPy 2.3.5、Torch 2.15.0+cpu，具体 wheel/解释器与源身份需在实际准备回执中核验。不能把 4,065 行的 full-batch OOM 当作编辑算法胜利。

先运行纯 meta-device 形状图，记录 autograd 保存的不同 storage 的逻辑字节总量 M、最大 storage A，以及参数字节 P。没有数值模型 forward、backward 或 optimizer step。冻结的工程选择门为 `M + 2A + 4P + 1 GiB <= 6 GiB`。这给实际 8 GiB cgroup 留余量；它是保守选择规则，不是物理峰值内存定理，CPU kernel workspace 仍由实际 memory.peak 记录。

满足门时直接用官方 full-batch 数值实现。否则使用明确命名的 `global-token-mean-accum256-v1`：固定顺序每段最多 256 行；对每段计算 sum token CE，再除以全体 fit 行的非 IGNORE token 总数，累加 gradients；完整一轮之后只执行一次原 Adam step。Saliency 基点梯度和 checkpoint loss 都采用同一分段规则。256 行 meta 检查也必须过门，否则资源资格失败，不能在结果出现后偷偷更换 batch。

设总有效位置数为 N，各段集合为 B_j。由于本模型没有跨样本的 batch statistics，实数算术下

\[
L(\theta)=\frac1N\sum_j\sum_{i\in B_j}\ell_i(\theta),\qquad
\nabla L=\sum_j\nabla\left(\frac1N\sum_{i\in B_j}\ell_i\right).
\]

因此分段保持完整批次目标和每轮一次 Adam 更新。FP32 reduction 与梯度累积顺序不同，故不宣称与原 full-batch child 逐比特相同；回退方法必须显式带上 implementation 字段。选择内存路径只看形状与固定规则，在任何 check/测试结果之前写入记录。

## 6. 八次 check 和两个先验选择规则

对每方法，全部八个候选先生成并保存，再用原 patch writer/executor 重建。格式、形状、FP32 有限性和相应编辑约束按官方方式验证；拒绝候选保留，不能拿它去获得额外 check。有效候选按固定 slot 顺序各消耗一次 `JointPatchCheckOracle`，budget=8。base 总是候选。

主要选择严格沿用 `choose_final`：最大 `S_new + S_old`，并列先较少变化参数，再较早 query；base 的 score=0、变化数=0。辅助的更严格诊断先过滤 `broken_old == 0`，再使用同一 choose_final 与 base。这里是“旧 check 上没有任何此前正确的命令变错”，比仅 S_old>=0 更严格；不声称这保证未见旧域零退化。

三种方法的两个选择都在 sealed readout 前落盘、固定 child SHA。对所有被选的不同 canonical child（包括需要时的 base）只执行一次 sealed forward；若两个规则或方法选择相同 child，则复用该原始预测。每个方法都报告主要规则和严格规则，不根据测试表现择优报告，不重新调参。未选候选不读取 sealed 正确率。

sealed 的文本/标签本来已公开，且原程序本轮已经复现过该结果。这个“选择前不看 sealed 输出”的执行顺序用于防止本次调参泄漏，不会把公开 benchmark 包装为新盲测。

## 7. 预算、计时和失败

固定工作量为三方法共 1,800 个 optimizer steps、saliency 另一次基点梯度、各方法至多八次 check；不会为凑运行时长循环。初步外层资源上限：65 行方法 3,600 秒，每个 4,065 行方法 10,800 秒；最终去重 sealed readout 600 秒。上限是异常停止保护，成功后立即结束；若不能完成固定网格，保留已生成 checkpoint 和失败状态，不把不完整网格冒充同预算完整对照。实际批准前须把这些上限写入最终命令合同。

记录安装/准备、经验验证、parity、saliency、每个学习率每个 checkpoint、全部训练生成、patch 重建、check 选择、sealed 读出和整体 wall。checkpoint artifact I/O 单列。完整 CPU 用专用 cgroup cpu.stat 差值；rusage 另列，不能冒充全部 descendant CPU。记录 memory.peak/OOM/退出码与所有失败候选。

与编辑程序相比，应同时列程序 update 耗时、BP 全网格与选择成本、被选 checkpoint 所处轨迹的累计时间。不能只取事后选中的 10-step checkpoint 当作当初完成搜索所需总成本。编辑程序此前 LLM 合成/搜索成本并未在这次 replay 测量，因此不能给出遗漏该成本的端到端“无 BP 优越”结论。

## 固定 primary source

- [官方 SCAN reference recipes](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/baselines/fit/scanrefs.py)
- [官方 seqgrad rebuild/Adam](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/baselines/fit/seqgrad.py)
- [官方 split 构建器](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/data/scan.py)
- [官方 counted joint oracle](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/evalkit/patch_check.py)

本协议源码和身份须经独立审查后才允许训练；meta 形状资源记录不能冒充已完成训练测量。
