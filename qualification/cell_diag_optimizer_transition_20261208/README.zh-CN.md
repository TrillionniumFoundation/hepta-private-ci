# 对角细胞的延迟教学与真实优化器转移

本次闭合的是一个具体研究接口：把已有、绑定固定参数目标的原始导数 proposal，交给真实 `Model` 的唯一 Adam 更新尾段，生成包含完整优化器状态的独立研究候选。
三个预先冻结案例在一次 Colab CPU campaign 中全部通过。它没有接入生产 PRED 参数 owner、独立 EVAL 或 adoption，也没有证明持续学习优势或 RSI。

## 修改与来源

生产修改仅为 `scripts/hepta_pred1/models.py` 新增四行：`fit_step` 算完原始 loss/grads 后委托私有 `_apply_gradients`，后者保留原尾段全部语句和次序。
研究 consumer 调用这同一方法，不复制 Adam，也不替换 `loss_and_grads`。

基于 [#8223 的精确 head](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eb22bd412a654c31e5037ce669291dec370dff1c)。原文件与候选文件身份如下：

| 项目 | SHA256 |
|---|---|
| 原始 Model，保留作独立 oracle | `bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b` |
| 本次 refactored Model | `b7cad5906b9ef808c300b5477bdddacc56730e898226722f41384aa467deb57e` |
| 冻结 PLAN | `2e3b00fa6b5de6d951eee08fbe3932b7f2c0dca375091114177927dc232d8226` |
| 冻结 source manifest | `4dc0d43d8d10aa53a3327f53e1b370ae680421433142456577155d9af2c6b8b5` |
| 完整 source archive | `e07b51d9d9e30f8f827f631774444e31ebc4a11e60518703fb3a1e55fd52669a` |
| 云端原始 evidence archive | `3ab4028fada7174ac9865a8a468a17cdbc699f61cf43ecc69afc14063b63ae42` |

`MECHANICAL_PROOF.json` 对比原尾段和新 helper 的 AST；恢复声明的抽取后，整个模块 AST 相同。
原有限性检查、控制参数检查、真正零梯度不消费动量、范数裁剪、步数增加和 Adam 运算顺序不变。
本轮没有重跑 #8223 的 26 个历史测试；新增实际执行限于下述冻结三例，且只覆盖普通 `diag_ssm Model`。

## 为什么导数身份与优化器身份要分开

固定目标的梯度 `g(theta; history, target)` 不依赖 Adam 的 `m/v`；先前导数身份没有绑定动量，并不构成原梯度合同错误。
一次训练状态转移还依赖完整 `(theta, m, v, steps)`、学习率、裁剪上限和实际参数迭代顺序。
新 consumer 另外绑定这些字节及输入 proposal、目标、ticket，并把实际 `Model.save` 文件哈希和输出完整状态写入最终候选记录。

反例使用相同参数、相同步数、同一真实 class0 梯度，只把 `by[0]` 的旧动量设为正负四分之一；旧二阶矩均为八分之一。
在该例未裁剪的 `g in (-1,0)` 下，下一动量为 `+/-9/40 + g/10`，下一二阶矩为 `999/8000 + g*g/1000`。
两个动量符号严格相反，因此实际参数更新方向也相反。
这是受控 optimizer-state 对照，不宣称两个状态来自同一训练历史。

## 冻结案例与实际结果

所有案例复用 [#8221 的已记录参数和输入](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94cdb50b7589d1c850d8f3052c226227ea32d53c/qualification/cell_diag_parameter_boundary_20261208)，起始 `steps=1`，已有非零动量。
输入维度、hidden、action 均为 1，类别数为 2；固定两步 history，没有新增独立任务，`N_new=0`。

| 案例 | 预先固定的判断 | 本次原件结果 |
|---|---|---|
| 普通转移 | 原 `fit_step` 与重构 `fit_step` 必须 bitwise；trace consumer 候选须在固定容差内等于原源码；实际走裁剪；真正全零梯度不动旧动量或步数 | 完整 `p/m/v/steps` 逐字相同；trace 候选最大状态差 0；原始梯度范数 `0.9244864003083288`，cap `0.25`；两个零梯度调用均保持所有状态 |
| 延迟反馈 | 缺标签保持 pending；期间真实 fit 改变 checkpoint 后，旧 proposal 前置拒绝；显式 replay-rebase 候选对照原新目标 fit | pending 字节不变且零 source calls；旧版本拒绝；重放候选完整状态最大差 0；旧/新梯度最大差 `0.00996191783655942` |
| 动量身份 | 相同导数身份、不同完整优化器身份；互换 commitment 拒绝；同一真实梯度得到相反 `by[0]` 更新 | 两导数身份相同、优化器身份不同；参数增量分别为 `-0.0003828033950765701` 与 `+0.0005157753127845604`；独立 `math.sqrt` 一坐标 Adam 闭式一致 |

trace/BPTT 加法次序一般可以不同，因此相关门预先设为 `atol=5e-12, rtol=5e-11`，一坐标闭式门为 `5e-15`。
这里观测到 0 差异不提升为一般 API 的 bitwise 保证。

延迟案例还运行一个明确隔离的 stale-gradient 算法对照：母模型不变，在 deep copy 上把旧梯度交给同一真实尾段。
实际新目标损失为 replay `0.41550203798865937`、stale `0.41553437441527125`。
冻结计划没有损失排序门；这一单例不能推出 stale learning 总有害，也不是学习优势实验。
被拒绝的含义是不能把旧固定参数目标梯度默认为当前固定参数目标梯度。

## 拒绝与恢复

14 个冻结拒绝全部按预定 code 返回，并保持所观察母对象/对照对象的 `p/m/v/steps` 字节不变、零原 Model 方法调用：

- 本地重复消费、错误目标、错误 ticket、错误 proposal commitment、已存在的候选目录。
- 布尔学习率、布尔 steps、超出 checkpoint i64 范围的 steps、错误 moment dtype、负二阶矩、非有限 proposal loss。
- 新 checkpoint 下迟到的旧梯度、建立意图后发生的动量变化、相同导数身份下互换的完整优化器 commitment。

四个候选均由同一个第二 Python 进程调用真实 `Model.load` 恢复。
文件哈希、完整输出状态身份、proposal 哈希与步数均匹配。该进程实际计数为四次 load、四次构造、零 forward/gradient/fit。
这证明本次研究文件恢复，没有把它写成 Rust daemon 冷启动、生产 owner admission 或训练事实认证。

## 实际预算与原件

| 计量 | 实际值 |
|---|---:|
| campaign / 完成案例 | 1 / 3 |
| 原始和重构 source fit 调用 | 6 |
| fit 调用中的实际 step 增量 | 4 |
| 共享 optimizer tail 调用 / step 增量 | 7 / 6 |
| 物理 optimizer step 总数 | 9 = 原始 inline 3 + 共享尾段 6 |
| 研究候选文件 | 4 |
| Model 构造，含冷进程 | 11 |
| 原 Model forward / `_step` / `_head` 总调用 | 8 / 23 / 12 |
| 新 FD / 新独立任务 / 外部 encoder / 依赖下载 | 全部 0 |
| 科学 campaign wall | `0.7852140710000128` 秒 |
| 包装器 wall，含启动与回收子进程 | `1.1292954749999922` 秒 |
| 包装器观测子进程 user / system CPU | `0.9381029999999999` / `0.088363` 秒 |
| 包装器观测子进程最高 RSS | `40728` KiB（Linux） |

共享尾段中的 factored fit 已包含在 fit 调用内，统计物理步时没有重复累加。
所有实际 BPTT 返回梯度、七次尾段的 before/gradient/after 数组及真实步数均保留。
计数器用 `sys.settrace` 仅跟踪精确 source code-object id，禁用行和 opcode 事件；异常事件和 return 事件分别保存。
本次目标 source frames 的实际异常事件为 0；这不是把 `sys.setprofile` 看不到异常误记为零异常。

环境为 Python `3.13.18`、NumPy `2.4.6`，使用已安装 NumPy、单线程 BLAS 设置、CPU，未请求 GPU。
HeptaRuntime request：`hepta-diag-optimizer-transition-043f-20261208-colab-v1`。
一次提交、一轮 campaign、无自动重试；已 `COLLECTED`，自有 Colab 资源于 `2026-12-08T22:52:44.637382+00:00` 确认 released。
平台没有提供货币账单；上述 CPU/RSS/wall 是实际可核计量，不能据此声称费用为零。

`evidence.tar.gz` 含 133 个成员，包括全部 as-run source、110 个登记输出、原始 stdout/stderr、冻结源包和 bootstrap。
下载后逐字核对 17 个源文件与全部 110 个输出哈希。`qa_readback.py` 仅读取归档数组和字节，另核完整状态/零梯度/冷读取/调用计数和一坐标公式；没有 import 或调用 Model。
预执行真实上游 `just fmt` 与 `just fmt --check` 均 exit 0，使用锁定 Ruff `0.15.13` / uv `0.13.9`，候选模型字节不变。
最终文档与 qualification 文件另按原 recipe 做格式收尾；该目录没有专属 formatter group，不把它说成全文已由 Ruff 检查。

## 阅读与复核

`frozen-source.tar.gz` 是完整可执行快照，包含两个独立 Model 包、diag trace、version boundary、固定输入、PLAN 与 manifest。
此目录中的四个 `.py` 实验/consumer 文件是供逐行审阅的原字节副本；直接执行 campaign 应先将完整冻结包解压到一个空目录。
重新执行是新的实验，不属于本次已报告的预算；本次交付没有再次运行。

无需执行模型的原件复核命令：

```bash
python qa_readback.py --evidence evidence.tar.gz --source frozen-source.tar.gz --output QA-local.json
```

## 剩余边界

新 consumer 是明确收窄的研究入口：有限 float64 `p/m/v`、`v>=0`、纯 Python 非布尔 int steps、参数量不超过 4096、正有限 float 控制参数；原 `fit_step` 的已有输入语义未被扩大或缩小。
当前 source identity 每次仍要读取源码及序列化完整参数；完整 optimizer identity 还要序列化 `m/v`。本次不声称高吞吐在线实现。

目标、ticket、history 和 digest 由调用者固定；哈希不证明外部保管、真实标签、独立性或梯度正确性。
同一 consumer 的重复消费受限，但跨进程全局 exactly-once、可信签发、anti-rollback 和生产 PRED 参数 owner 尚未实现。
create-only checkpoint 后才写最终 candidate 记录；不是多文件 crash-atomic 事务。中途失败可以留下孤立文件，不能当作成功候选。
母模型始终不更新；本轮没有安装候选、签发 EVAL 或采用更新。

下一阶段需要显式连接实际目标数据的时间顺序、延迟标签和候选生命周期，并由独立评估判断预测收益；完整转移字节身份本身不能代替这一步。
