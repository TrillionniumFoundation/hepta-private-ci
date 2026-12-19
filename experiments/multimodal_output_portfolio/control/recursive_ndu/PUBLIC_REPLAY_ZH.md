# PUBLIC_REPLAY：已发布字节的完整 VJP 迁移重放

## 结果与范围

唯一实际任务 `1a276091ed3-10ced-1ac16` 经标准运行时确认 succeeded / exit 0，输出完整且持久。
从固定 Git 快照建立隔离输入后，完整重算原 **12 格**全参数 VJP；
四个结果 NPZ 的 **104 个数组、7,876,892 个值**，名称、dtype、shape、C-order 字节全部相同。
四个 NPZ 容器的 SHA256 也完全一致。

端到端耗时 15.54271386 秒，数值主函数耗时 13.29294178 秒。
这闭合公开输入的迁移重放问题；所用请求原来已开放，没有新增训练或 heldout 样本，
不能把同一结果重现算成另一次独立实验。finite36 候选任务没有因此复跑。

## 独立公开合同

原全参数审计源的 H2 父 manifest 门绑定 `cebc8a4c...`；
公开路径脱敏改变 JSON 字节，使公开父 manifest 为 `5361a282...`。
原 full-generator manifest 与公开 manifest 则分别为 `cf0ff9ef...` / `dc46043b...`。
这些是明确不同的字节合同。

本次旧源、旧常量、旧结果与旧收据全部保留。新增 loader 核验公开清单；
新增可见数值副本仅改路径参数、H2 公开 manifest 常量、说明和 report schema。
从 `torch.set_num_threads(1)` 到主函数返回的完整数值区段逐字与旧源相同，
SHA256 为 `1377167dc05d9d3c99b1661f19154e2f92044dc7bed5b6af6b315a1c7f3df6d7`。
旧源原 `cebc...` 常量仍被显式核验存在。没有修改原哈希函数或 monkeypatch 旧门，
也没有声称旧 main 对另一份 manifest 通过。

数据 commit 为 `d15ad99f992ccaf90cb3683688a79843bf0fc824`，
tree 为 `858ba9bb5cf55d8e409acf383010c3b5a9dee2d5`。
清单在 commit `9d139f5840c742e7f35404279a65ae7fa568de94` 发布，
SHA256 `fc385dbe1517ec48f7cd26f735d526e2c5e58e0fae8609d590072eeb7ffcd9b7`。

实际只读 git show 指定快照下的 repository_path，把原字节写入独立目录，
不修改 Git checkout 或用私有科学目录替代公开输入。
13 个科学源核 Git blob / SHA256 / 长度；六组 manifest 和全部成员逐字核对，
完成后再次核验所有物化文件。目录别名只解决 Python 导入名，源内容不变。

| 范围 | 数量 | 字节数 |
|---|---:|---:|
| 科学源 | 13 | 174,118 |
| 精确绑定的 family manifest | 6 | 逐件见清单 |
| 全部数据及元数据成员 | 138 | 80,640,404 |
| 其中 NPZ / PT 数值成员 | 117 | 74,038,970 |

80,640,404 是全部 138 个成员大小，不能误写成 117 个数值成员大小。
本次未参与计算的 sealed sample 和其它 controller 文件仅做字节校验，没有反序列化或用于选择。

## 数值覆盖

执行原 seed 11 H/O × latest/initial_only × eta(0,0,0)/(4,4,4)/(2,4,8)，
32 请求、60 hidden、H2 噪声 0.20、预算 25,184、固定 T 和原历史策略。
67 张量 / 16,792 参数完整保留，其中 base.refine 的 624 个结构零参数没有删除。
平均参数偏导共 201,504 个。

原 F64/NumPy 前向、utility-adjoint 与直接 AD 链式核验、原 5200-head 链式核验，
以及 67 参数块和两个 dense 方向、1e-5/1e-6 两个中心差分步长全部重算。
52,992 个请求方向核验、1,656 个平均方向核验均通过。
最大请求 FD 误差为 1.85881020e-10，平均 FD 误差 1.15587626e-10，与原结果相同。
原误差、kink 和 clamp 门没有放宽。

每个 NPZ 的 26 个数组包含参数、方向、posterior、完整 U/z/core、活动和终局 pair、
三配置的完整平均梯度、根值、请求方向投影、请求梯度范数、策略及完整 FD 根值。
逐数组要求 finite、同 dtype / shape / 字节，**不增加浮点容差**。
每个数组的字节 SHA 与完整比较在 public_replay_analysis.json 中保存。

| NPZ | 数组数 | 原 / 重放相同的 SHA256 |
|---|---:|---|
| full_generator_vjp_11_hepta_latest.npz | 26 | 1b1286650717753753b527d988a420d35f2c80c553742a929bb55300195ee516 |
| full_generator_vjp_11_hepta_initial_only.npz | 26 | da8ca3935843498aa2b259320aafeb1b2fe38abb905d96fe10104b5845cbbb88 |
| full_generator_vjp_11_ordinary_latest.npz | 26 | d2e140e93f26908bb758d6de47926e136846acad0f4c947f8c66fad301164b95 |
| full_generator_vjp_11_ordinary_initial_only.npz | 26 | 90e229d017c8a3bb3daf335a3446a280e3c47d5cf402f6076c421f486465a2b7 |

逐数组精确一致是执行前冻结的门；容器 SHA 也一致是额外观察。
这是固定软件与硬件环境中的迁移见证，不保证任意平台或依赖版本都位级相同。

## 重放成本与收据

本批重新支付完整导数审计成本。实际 Torch forward/backward linear MAC 为
489,157,632；NumPy 的方向扰动前向为 900,254,592；四个模型额外基线为 3,261,792，
合计 **1,392,674,016 linear MAC**。基线成本由每模型 69×2×2=276 次相同固定稀疏
FD 调用的账本推导，并另计一次。特殊函数、CE、哈希、压缩、解释器和 I/O 不包含在该线性指标中。
详细每模型 hooks 和 NumPy affine 账本保留在科学结果与收据。

使用已有 CPU venv，单线程，CPU quota 100%，memory max 1.5 GiB，
科学限 300 秒、持久任务限 330 秒；没有安装依赖或新增 GPU 作业。
这笔开销归属迁移验证，不计作又一次独立训练。

源 staging / compile 任务 `1a276086e5d-10ced-1ac0e` 在科学执行前完成。
三份预冻结源如下：

| 文件 | 字节 | SHA256 | Git blob |
|---|---:|---|---|
| replay_public_full_generator_vjp.py | 13499 | 0ad0d56cfb6dd4f73fc790b37017c752f40c034fec2f001e074ccee8e7a4e577 | e0a6868a03886f999f97843abe7814f20ccc9672 |
| public_full_generator_vjp_body.py | 21523 | 2c21f9674ed18bc281208343b82558efd5dcac5bff6ba994ba563538acf7f61d | 21932ef426a7a3a5f1addd489e7d6bc5f5a5db4b |
| PUBLIC_REPLAY_PROTOCOL.md | 6230 | fc566714630024bffd482b8ee1a339c2f5c0a5cef2a62971ac4c4f4757279c60 | f82e732889eee3d295f73d049d8c7bc41f59a351 |

实际小摘要 public_replay_summary.json 为 3,308 B，
SHA256 `acdad5e4a1e6eb29d7849f87701c409934dcd8c1e36c2e292bf3f9438049f356`。
原执行 manifest 为 2,379 B，
SHA256 `da4f4c78c6ae96316590b23934d8ba2ac604b84d3ba66b510d8d21af8bfde281`；
绑定 11 个输出成员，包括科学 JSON、四 NPZ、逐数组比较与物化清单。
发布若对科学 JSON 的操作员路径做明确脱敏，另行记录公开映射和新 manifest；
原收据与数值 NPZ 保持原字节。

本次不学习 posterior、law 或 eta，不扩大 H2 的全局性，
不证明生成器的一般训练收敛、全模态质量或低成本部署。
它使原已开放证据在公开输入合同下可以完整复核。
