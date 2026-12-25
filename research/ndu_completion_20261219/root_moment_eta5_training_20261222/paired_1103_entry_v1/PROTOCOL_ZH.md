# 固定 1103 两目标配对训练：薄入口 v1

## 本次实物范围

新增 `run_root_moment_pair.py`（92 行，包括来源/失败/完整结果字节门），直接调用已经冻结的 `train.fit` 两次。它没有第二个训练循环、优化器实现或通用 owner。相邻 `model.py`、`train.py` 完全复用 root_moment candidate_v1；`common.py` 完全复用原 7157 B 源码。没有修改旧 CLI、默认路径、旧 checkpoint 或旧科学门。

本批只创建不可变 Git blobs 并完整读回，0 H、0 AST/import、0 fixture、0 训练、0 host 写、0 tree/commit/ref。两条请求模板仍明确不可派：Root 尚需固定当前运行库、真实 8 项回归结果、输入位置和 H 资源合同。

## 初值、数据和事先固定的选择

Root 已明确采用原初始化 seed **1103**。完整原 SOURCE_FREEZE（3228 B，SHA256 `6495e0d549b6cb5e325916b7ca598b8bd87442610b4f469a2df0037fef74355b`，Git blob `1c4b864362deacfa71b7560e1c08ea23b683ca66`）固定了以下原字节：

| 输入 | bytes | SHA256 |
|---|---:|---|
| train.npz | 211074 | 912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5 |
| generator_1103.npz | 63135 | f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5 |
| actor_1103.npz | 13456 | 3bd5b97faaf6f344350d8eed2006311025500e91ba56836fee80904f73b58918 |


旧 7103 的 STEP600 是已训练状态，不能当作初始状态。本批只登记其初值谱系尚未接合，不继续追踪，也不使用它。1103 的选择依据是现成初始化身份，先于任何本轮训练结果；没有按外部三组负结果选 seed、学习率、批次、停止点或权重。原 mean_utility 的历史 600 步结果不复用，本轮明确执行两次 fresh fit。

原数据包含 1078 条训练 context，x=<f4>[1078,128]、target=<f4>[1078,64]、id/label=<i8>[1078]。原 data.py 使用 sklearn 划分 1797 条原数据并产生一次固定噪声；完整已读源码为 blob `3f24fda8fe94498545667a80a836f216fb7eee70`。新入口不导入 data.py、不调用 sklearn、不重新划分或生成噪声，只读取保存的 NPZ。

512 条 cohort 固定为 101091 B、SHA256 `1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47`，原 INPUT_ORDER 为 blob `5fd9fb526dd89b66c8088a670b0bf1720f7d90d5`。入口逐数组要求与 train 前 512 条的 dtype/shape/全部元素一致。这是已知训练域，不能称未暴露 holdout；此入口只核其身份，物理 q+ 评价仍未运行。

当前 generator_1103/actor_1103 的可读 host 路径未在本轮重新观察；SOURCE_BINDINGS 的当前位置保持 null。原 train/cohort 已知历史或恢复路径与“当前文件可用”分开。不存在时应原样失败，不用新生成数据补齐。

## 两次 fit 的唯一目标差异

固定顺序：mean_utility，再 root_moment_eta5。每个 fit 都从同一两个原 NPZ 重新创建 JointLowCost 与空 Adam 状态，joint 臂、float64、600 步、64 batch。theta 学习率 1e-4、phi 学习率 1e-3；Adam betas=(0.9,0.999)、eps=1e-8、weight_decay=0、foreach/fused/amsgrad=False。CPU 线程 2、interop 1、deterministic=True。完整原 PLAN 由原 common.py SHA 和 PAIR_PROFILE 双重绑定。

只调用一次原批次生成式 `np.random.default_rng(1201103).integers(1078, size=(600,64))`，保存 1103_batches.npz，并将同一数组传给两 fit。每次返回后核批次摘要不变；两 fit 返回的完整初始 parameter_before 摘要必须相同。批次实际 SHA 在运行前是未知值，不预填。

默认目标仍为 `-mean(utility)`，原运算不增加 moment。新目标为同一次 320 叶树上的 `mean_x sum_leaf p*exp(-5*(quality-5e-6*MAC))`。概率和 reward 两条梯度都保留，没有 detach、batch log、先平均 utility 后取 exp 或平均 conditional CE。

只有 root fit 的评分额外保存连续 F64 moment。mean fit 的最终 moment 在此仍未计算，不能拿 root fit 的数值代填。两 fit 的训练、初末评分、参数和优化器快照沿用原完整输出。任何后续物理 q+、160-bit 外包、固定 epsilon 鲁棒评价必须独立登记新工作；本批不产生它们，也不把目标差异说成旧负结果的已证唯一原因。

## 当前运行库与八项资格

common.py 本身只依赖标准库、NumPy、Torch，没有 sklearn。原 CPU WHEELS.json 为 blob `2ab02739a1c2e8ee9abdc8557c4a9e54b6402167`，4263 B、SHA256 `f06d6cd14dd0344c6e04a3eb0c4ba43e69b9f82b7b2f3e1c29ce36deadacef48`；12 项历史 wheel 的完整版本/大小/SHA 见 SOURCE_BINDINGS。它们是可复用来源，不是当前包已安装的证据，也不是授权下载安装。

要求 CPython3.14.4、NumPy2.3.5、Torch2.14.0+cpu，实际 prefix/executable/完整 runtime profile 由 Root 新绑定。新入口不用 common.runtime 的旧绝对 venv，不用旧 common.verify 或旧 train.qualification_gate。它只在已审 Root AUTH 后检查实际版本、CPU、模块位置、三个 primary 文件首末字节和本地实际模块路径；完整依赖/maps 闭合仍是 Root 当前运行库准入的职责，不能把三个 primary 当作完整运行库证明。

必须先跑 candidate_v1 已有八项回归，原 candidate MF SHA 为 `f633f6fabe5f8f67e6d477a0023b608d878f87a72105277c18eee276cf454cd6`。AUTH 中实际退出码、终态/EOF、8 项通过、H/结果身份均待 Root 填写，模板 null 不会放行。不新增另一套合成资格，也不将旧 Python40、Rust8 或旧模型资格替代本次新目标回归。

## 工作、输出和失败边界

两 fit 总共 1200 次更新/反向、1268 个 objective batch、81112 次 context、25955840 个叶值。新 root 模式增加 12977920 个标量 exp 元素（包含该 fit 两次1078评分），loss 不增加 log。原 softmax/sigmoid 等成本仍存在，不能把这个 exp 数当全程序所有 transcendental 调用数。

按原完整树线性层形状，前向每 context 为646432 MAC，两 fit 合计52433392384；这是训练枚举的规划量，排除反向、优化器、非线性、排序、复制与 IO，不能当作物理生成单路径的 MAC。完整计划见 WORK_PLAN。没有测得速度、内存或质量改善。

两 fit 共用从入口开始计时的同一 deadline，AUTH 必须给正整数 work_seconds≤7200；600×64、学习率、输入及 modes 都不可由 AUTH 改动。原 fit 在 batch 入口检查时间；执行中的 native 运算仍由 Root 外层 H 限制。H timeout/CPU/memory/output cap 在模板保持 null，Root 需要先明确实际合同。本薄入口不另造 OS sandbox 或总 IO owner。

唯一新输出根为 /home/qian-qi/.cache/ndu-root-moment-eta5-paired-training-282018167c22-v1/train_run_v1，必须不存在。两个子结果位于 mean_utility/1103_joint 与 root_moment_eta5/1103_joint，各沿用原 RESULT.json/MANIFEST.json。外层 PAIR_RESULT.json 使用新建文件、flush/fsync 和完整序列化字节回读。

首个 fit 失败即停止，另一 fit 保留 not_started；原 attempts/updates/FAILED_STEP 和部分参数原件不删。completed_updates_closed_fits 明确只统计已闭合 fit，不能把失败 fit 费用置零。源/输入/三个 runtime primary 首末检查失败独立保留；PAIR_RESULT 写入或回读失败返回非零并回显原首错与收尾错误。AUTH/输出创建前的拒绝由实际 H 记录，不伪造成功结果。
