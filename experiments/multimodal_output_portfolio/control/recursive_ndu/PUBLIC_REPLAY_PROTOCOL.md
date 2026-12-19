# PUBLIC_REPLAY：已发布字节的全生成器固定策略 VJP 迁移重放协议

本协议在数值重放前冻结。它只解决公开路径脱敏后父 manifest 字节改变造成的输入入口不兼容，不产生新训练样本、模型候选、超参数选择或独立科学样本。原科学源码、原 SHA 门、原结果和原运行收据保持不变。

## 精确公开输入合同

唯一数据快照为 TrillionniumFoundation/hepta-private-ci 的 commit
`d15ad99f992ccaf90cb3683688a79843bf0fc824`，tree
`858ba9bb5cf55d8e409acf383010c3b5a9dee2d5`。

清单 `public_replay_input_inventory.json` 由 commit
`9d139f5840c742e7f35404279a65ae7fa568de94` 发布，86,601 B，
SHA256 `fc385dbe1517ec48f7cd26f735d526e2c5e58e0fae8609d590072eeb7ffcd9b7`。
仅通过只读 `git show <snapshot>:<repository_path>` 从已存在本地 Git 对象取出字节，
在新的独立工作根保存文件；不更改该 Git checkout、分支、旧工作目录或旧源。

校验 13 个科学源的 Git blob、SHA256 与长度；完整核验清单六个 family 中所有成员和各自
public manifest。117 个 NPZ/PT 原字节的 original/public SHA 与长度必须一致。
只按本协议读取当前已开放 H2/VJP 所需数值；其它文件仅做字节身份检查，不解包 sealed 数据、
不加载其它 controller checkpoint，也不调用原数据生成或训练入口。

公开 manifest 的精确 SHA：

| family | SHA256 |
|---|---|
| original | 520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d |
| residual | 9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a |
| recursive | 038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80 |
| fixed_settlement | 79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d |
| h2_head_vjp | 5361a2823cec44dea18185a6557d260cd0071d72826c61fb85842b26f73d0df4 |
| full_generator_vjp | dc46043b43b6d04d3dd4d635c4f0bfb93782edabf919e5bec61041770ebbe646 |

公开 fixed T 目录的仓库名为 `recursive_fixed_settlement`。
原 H2 manifest SHA `cebc8a4c...` 和原 full manifest SHA `cf0ff9ef...`
仍代表原执行输入合同，不能声称它们与公开 manifest 是同一字节。完整原值由清单保留。

## 独立新入口与原源码关系

新增 `replay_public_full_generator_vjp.py` 负责公开字节加载、清单核验、输入隔离、
新数值入口调用、原结果逐数组比较与输出收据。
新增 `public_full_generator_vjp_body.py` 是原冻结
`audit_full_generator_vjp.py`（21,605 B，SHA256
`daee72fda48f4c71edd97bfaf691a08de598619a33a2ee4fd03e7986b7615da0`）
的可见独立副本。新文件仅更改：

1. 文件说明和 report schema；
2. sources / inputs 目录参数以及 CLI 参数名；
3. 新副本的 H2 manifest 常量，精确绑定上述公开 SHA。

所有数值循环、误差门、forward / adjoint / FD 方法、费用与科学完成条件逐字保留。
新副本 SHA256
`2c21f9674ed18bc281208343b82558efd5dcac5bff6ba994ba563538acf7f61d`，
21,523 B，Git blob `21932ef426a7a3a5f1addd489e7d6bc5f5a5db4b`。
入口额外检查从 `torch.set_num_threads(1)` 起到主函数返回的整个数值区段与原源逐字一致。
原源中 H2 的旧精确 SHA 常量必须仍存在；不修改或 monkeypatch 原常量、函数或哈希计算。

复用的 encoder/core/first-passage/residual/head/NumPy/伴随文件全部来自上述 d15 Git 快照，
以原字节复制到隔离 sources 目录。stage alias 仅解决导入名，不修改内容。
报告明确这是新 public 输入合同，不声称原 `main` 对不同 manifest 通过。

## 重放范围与先验门

执行原完整 12 格：seed 11 H/O × latest/initial_only × eta(0,0,0)/(4,4,4)/(2,4,8)，
同一已开放 32 请求、60 hidden、H2 噪声 0.20、预算 25,184、固定 T、固定原历史策略。
保留 67 张量 / 16,792 参数与结构性未调用的 base.refine 624 零参数。

重算原全参数 AD、utility-adjoint 链式核对、原 5200-head 链式核对、
67 参数块方向加 2 个 dense 方向、两个固定 FD 步长 1e-5 / 1e-6。
请求方向核验应完整为 52,992，平均方向核验 1,656。
原钳位 / kink 边界门、F64/NumPy 前向门、FD 绝对2e-9/相对2e-6门保持不变。

对输出四个 `full_generator_vjp_11_<mode>_<arm>.npz`，
与 d15 公开原字节 NPZ 比较所有数组名集合、dtype、shape 和 C-order 字节。
**每个数组要求逐字节相同，不增加浮点容差。**
容器 ZIP 的元数据或时间戳不作科学同一性要求；报告 NPZ 文件是否也逐字节相同。
原输出 NPZ 仍按清单绑定 original/public SHA，相同数组不能代替输入字节验证。
拒绝 object dtype；使用 `allow_pickle=False`；所有科学数值数组需有限。

比较所覆盖的数组包括原参数、方向、posterior、完整 U/z/core、活动/终局 pair 索引、
三配置的完整平均梯度、根值、请求方向投影、请求梯度范数、策略及完整 FD 根值。
任何缺失、额外数组或字节差异均使 replay incomplete；完整差异收据保留。

## 成本、失败与收据

运行在已有 CPU venv，不装依赖，不调用 GPU，不访问新评价集。
先验证全部输入，再启动数值阶段。科学阶段限制 300 秒，持久任务外部限制 330 秒，
CPU quota 100%，memory max 1.5 GiB。原已核 AD/forward/FD 账本完整重算和保留；
它是重复迁移验证成本，不作为新增训练证据。特殊函数、I/O、哈希与压缩不冒充 linear MAC。

输入与源在完成后再次逐字节核验。保存读取自 Git 的完整 materialization 清单、
科学输出、每个数组的 dtype/shape/字节摘要、总体比较与实际运行收据。
新工作根必须不存在或为空；失败、部分输出与原 job 身份保留，未知终态不以新 key 复跑。
如果入口或协议出现缺陷，保存旧版本和失败收据，另行版本化修正；不通过放宽数组门追认成功。

公开文件重放完成只闭合本次公开输入合同的迁移问题。它不把原已开放请求变为新 heldout，
不扩大 H2 的全局性，不学习 posterior/law/eta，不证明 full generator 的一般训练收敛或质量提升。
