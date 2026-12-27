# 从抽象策略返回共享 Q147：最小真实 H 提取合同

状态：准备阶段，未执行任何新 Actor、head、H 提取或优化。已完成 viability 的实际成本与结果保持原样。

## 目标与保护队列

目标模式固定为 SQ。对本次已曝光 fresh128 的 17 个缺口世界，使用 viability 在新价值计算前已经冻结的 SQ 完整策略及其 136 个 world/state 闭包行；S 作为抽象对照，不根据价值选择目标模式。其余 111 世界使用原 BP4 完整动作向量。对每个固定 law 单独求根的正概率后继支持，最后按 world/state 取并集。这个新增 selector 步骤只解析保存数据和遍历支持，不生成价值、策略优化或新权重，但支持遍历、边检查和实际解码成本要计数。

新 selector 冻结以前不提取 H。其规模应为 136 加上其余 111 个世界的闭包行数，最终由原图确定；不能预先把 136 当完整保护域，也不需要重新跑全部 56,392 状态。旧 design161 使用已经合格的 π* 1,387 行，无新 Actor。两个数据域必须分别保留 world 身份及原 state 编号。

设目标策略为 π*，新网络策略为 π'。若在 π* 对每个固定 law 的根可达集合并集上逐状态保证 π'=π*，则两者的实际可达集合和所有根回报相等。证明按从根展开的相同动作与相同正概率转移归纳即可；不能只保护旧 BP4 可达集而忽略目标新动作产生的后继。

由此，17 个 SQ 根可以继承已验证的包络保证，其他 111 个根保持原 BP4 回报；旧 design161 也继承其 π* 保证。该命题以真实共享权重确实实现所有所需动作、固定 body/B/物理解析器及原输入语义为前提，不由抽象策略本身推出。

## 为什么需要新的真实前向

原 fresh128 每世界 `FULL_FORWARD.private.npz` 包含 `common_mass`、`common_bank`、合法 masks，以及五个端点的 q、belief、logit 和 actions；没有 H49。不能从四个 head 输出反推 48 维隐藏表示，也不能把重新执行 trunk 记作零 Actor。

原 Actor 的数学顺序在 `inputs/original_sources/joint_deploy.py`：先 `represent(public,state)` 得到 mass、bank、pub，然后 `out=w2 @ tanh(w1 @ concat(pub,mass,bank)+b1)+b2`。前三区 continuation 输出，加上第 4 区 Belief logit；终端分数为 `0,1-2p,2p-1`，其中 `p=sigmoid(clip(logit,-700,700))`。固定 state 下 H 不依赖 Q147，也不依赖 B49；未来本阶段仍固定 B 与 body。

可直接复用被动捕获器 `direct/source/actor_capture.py`，原件在本地 `research_tmp/full_pair_archive_transfer/verified_extracted`。其 `PassiveNumpy.tanh` 返回原 `np.tanh` 的同一对象，仅保存引用，不改变原 head matmul 之前的值或调用顺序。对 selector 每行执行一次原 BP4 `Actor.predict`，捕获 48 个 F64 word，再附精确 +1 bias；同时逐位核对原 FULL_FORWARD 的 q6、belief、logit、mass33、bank9 及合法 first-argmax。

未来实际成本为 N 次 BP4 Actor/body/head，其中 N 为新 selector 的行数。保存的 fresh128 没有旧 H，因此不能宣称 H 与不存在的旧 H 逐字相同；证据链是固定源码/输入/数值 profile、被动捕获、全部既存输出字段逐字相同。旧 1,387 行 H 则直接核原 NPZ 字节，不重计算。

## 原平台合同与路径

原 fresh128 根：`/tmp/wsp601614-bp4-pair-fresh128-20261218-v1`。世界为 `run/worlds/<tag>.tar.gz`，含六个有完整内清单的原文件。完整原档案 SHA256 为 `1c8a0394d047e56c602a5e319ecb9f1b8af12ca399821c39ea4bffc26a9511ee`；353 项总清单 SHA256 为 `041df162d51dc62d5928bba340c489f4a60d50646378750c14a09e1e1399d048`。

实际 Actor 必须使用原 desktop venv `/tmp/wsp2a7-matched161-environment-v1/venv/bin/python`，Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0、两个 OpenBLAS 0.3.30/Haswell image、每库 1 thread、FE_TONEAREST，以及原 affinity **0–47**。完整 profile 为 `NUMERIC_PROFILE_FROZEN.json`，2530 B，SHA `91eb9712cadea126f5b9446a63fb9a7f1f3d0f60fc6af54e481ea151d0c0df3a`。不能把 affinity 改成 CPU0 后仍声称与这个 profile 字节相同；只读 selector 可以使用明确独立的本地 stdlib 平台，不冒充 Actor 平台。

主要原件：

| 角色 | 原相对路径 | SHA256 |
| --- | --- | --- |
| BP4 参数 | `inputs/models/matched_bp4_f32.safetensors` | `1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134` |
| Actor | `inputs/original_sources/joint_deploy.py` | `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26` |
| 联合任务 | `inputs/original_sources/joint_task.py` | `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5` |
| legacy 任务 | `inputs/original_sources/legacy_task.py` | `d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06` |
| 原 AST/Actor loader | `inputs/vendor/original.py` | `76932656db062610375356037a9dd131390ea1ec2ee8ab4022bc89e324eecc76` |
| 被动捕获器 | 已验 pair 原档案 `direct/source/actor_capture.py` | `437bd8b5679ed56d0be1759b9004d360857cf82741092ae8a5ed17224b8bcc9d` |
| profile 采集 | `source/numeric_profile.py` | `481b4533fdc0f77d3cc530aae0a3bcecaf2a4927a00d0afa03e781ef9e2d2571` |
| tensor codec | `source/tensor_io.py` | `7c56040ade3c9ecff9e5b6163bb9ed0097373672af58e55284252f7aaee2c9d3` |

旧 design161 输入为 `/tmp/wsp601614-bp4-center-preflight-20261218-v1/output/PROTECTED_INPUTS.private.npz`，576308 B，SHA `e175023ff8c0e68077f7dc2409a9430cd4af0951c67bedaf09b516aeab7362c8`。原 π* 完整动作向量 SHA `63b13d6f1d823560011194862fd22baaf0c7faf5b8ed8120d4fcafafa76101ad`；该策略只把 iid45/state23 的 READ2 改为 WAIT1。后续 selector 只引用其已核来源，不重跑 1,387 行或 71,433 状态。

## 提取之后仍必须完成的门

先按 H49 原字节、legal mask 与固定终端 score words 检查要求动作是否冲突。冲突会否定当前固定目标的共享输入表示；无冲突只排除一种必要性障碍。随后约束所有合法竞争动作：对目标 action w，竞争者索引 u<w 必须严格胜出，对 u>w 允许平局；固定终止对固定终止比较直接按原 word/tie 判定，不能统一加正 margin。

共享 Q147 的储存误差、dot 数值界、预声明编辑预算、所有状态约束以及独立实际 Actor 全根门需要新的完整冻结协议。当前不运行可行性求解、不补采新世界、不重选候选、不追认历史 direct planning=false。新的科学执行必须单独明确计费并保留失败，而不是把图策略证书当成已修好的 checkpoint。
