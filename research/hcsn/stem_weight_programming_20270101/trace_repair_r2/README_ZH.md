# HCSN 失败驱动构权、有限轨迹与组合消费

本目录集中保存一次可复核的局部权重编辑闭环：从已有真实失败提取边界合同，在固定整数 Program 的可编辑列中求解权重，再由独立解释器、原生 HIA 单步执行和原 Session 的组合任务分别验证。

## 本轮已实际完成

| 层次 | 实际结果 | 原件 |
|---|---|---|
| 失败到候选 | 15 项开发测试通过；复用原有限求解器构造一个候选，改变 4 个坐标，L1=4 | `development_attempt1/`、`candidate_attempt1/` |
| 独立最小性 | 穷举 5,184 个可编辑列赋值，8 个满足目标及保护合同，唯一最小值为 4；候选达到该值 | `independent/evidence_local_v1/formal_oracle_attempt1/RESULT.json` |
| 全输入保护 | 144 个二值状态/事件输入；目标输入满足新边界，其余 143 个完整 Step 保持 | 同上 |
| 冷加载原生消费 | 两个已有、身份匹配的 HIA 整数库：288 个有效输入、232 个无效 FFI 输入、2 次错配拒绝，0 差异 | `native/attempt1/RESULT.json` |
| 有限轨迹 | 完整转移表、可达闭包、最短分歧、裸程序循环及原 Session 的预算抽象 | `finite_liveness/RESULT.json`、`finite_liveness/ANALYSIS_ZH.md` |
| 新组合消费 | 每臂 54 个有限两阶段工作流；父完成 6 次/72 次尝试，子与直接控制器各完成 16 次/132 次尝试 | `independent/RESULT_AND_LIMITS_ZH.md` |

这里的最小性只针对合同指定的固定守卫、固定结构、单个活动列的存储域。新候选与此前恢复子模型的字节相同；本轮新增的是从失败合同求出候选的实际管线、独立最小性证明与组合消费，不是凭相同字节声称获得新的能力。

冷加载资格复用了严格匹配的已有原生库，没有宣称重新编译。组合任务由合成语义对象提供名称、位置与效果，执行原有 Session；没有新应用运行、GPU 训练或生产 owner 采用。各层检查不能相加成独立用户任务数。

## 身份与提交

| 对象 | SHA-256 或 Git commit |
|---|---|
| 源码两阶段提交 | `1037615459b5952dc8fef6f54f4ced9897bd47cf`、`9243a9d427004f99cf7dbb26723aa75b328fa148` |
| 失败、合同与构权原件 | `072acb1cdf7327b6910c470a22f63627cca660a2` |
| 父模型文件 | `7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d` |
| 子模型文件 | `5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c` |
| 外部目标合同 | `242d3761e42e9bf2cad6d4eb785e9ae055a70a101cc245d7f440ad5e382d03fa` |
| 独立形式结果 | `4e7af91fd8ec2a3f9d7742ea8fdf330335ee895b882cf48665fe2b9c9e878e16` |
| 原生资格结果 | `34cf420c5f55fbd74a1a8b7bcb46099f66b5c34d9387a9ce84f7b8cc8f9c75d8` |
| 组合原始 trace | `9d76f4fdd09a707693389e3444438aab1270ca178e8e0ee02f9cb74206adfa41` |
| 组合独立评分 | `a06e0799c200ea55ee63e91fd1f707064ea78d1682fadc58a3d2c390705e69b4` |
| 有限轨迹结果 | `6be25fc544fe0e26a7d57b44b5882e96536a8f0910873bf353947ef3d746cdff` |
| 本轮证据集成 | `74af3a11e2b0e1f97d2409aeeb22658660fe8127` |

原生材料在执行环境离线前已完成。恢复后 8 个原文件全部读回、摘要一致，并已保存 Git；`native/RAW_RECOVERY_READBACK.json` 更新了早先离线快照中“原件暂时不可访问”的状态。独立 oracle 的旧 14 项 controls 完整 RESULT 仍缺失，只保留实际退出和通过数回执；没有重跑后冒充原件。

## 如何复核

在完整仓库、依赖满足且源文件符合 `independent/RUNTIME_LOCK.json` 的环境中，从仓库根目录执行。下面输出目录必须尚不存在，重复执行须选择新的目录，不能覆盖已有尝试：

```sh
HEPTA_REPAIR=research/hcsn/stem_weight_programming_20270101/trace_repair_r2
HEPTA_REVIEW_OUT=/tmp/hepta-repair-independent-review
python -B "$HEPTA_REPAIR/independent/finite_oracle.py" \
  --parent "$HEPTA_REPAIR/candidate_attempt1/PARENT.model.json" \
  --candidate "$HEPTA_REPAIR/candidate_attempt1/CANDIDATE.model.json" \
  --contract "$HEPTA_REPAIR/candidate_attempt1/TARGET_CONTRACT.json" \
  --output "$HEPTA_REVIEW_OUT/formal"
python -B "$HEPTA_REPAIR/independent/composition_runner.py" \
  --runtime . \
  --parent "$HEPTA_REPAIR/candidate_attempt1/PARENT.model.json" \
  --candidate "$HEPTA_REPAIR/candidate_attempt1/CANDIDATE.model.json" \
  --output "$HEPTA_REVIEW_OUT/composition"
python -B "$HEPTA_REPAIR/independent/grade_composition.py" \
  --trace "$HEPTA_REVIEW_OUT/composition/TRACE.jsonl" \
  --output "$HEPTA_REVIEW_OUT/grade"
```

这些命令是复核入口，不能代替保存的首次执行记录。原始组合大文件以逐文件 gzip 保存，`COMPOSITION_ARCHIVE_MANIFEST.json` 记录压缩与解压后的字节身份。

## 由结果直接产生的下一层问题

1. **任务 owner 的共享预算与期限。** 原 Session 只约束单次会话；组合 runner 的共享预算此前由外部循环扣减。需要让实际 owner 在创建下一阶段、分化模型切换和 proposal 生成时保留同一本账。pending 超时必须保留未知效果，不能冒充 `no_effect`。
2. **预算可达性。** 当前两阶段合同每阶段至少需要一个有效 proposal。当无 pending 且剩余尝试少于未完成阶段数时，整个计划已不能完成，继续尝试只增加成本。该判据来自合同，不需要预知抑制次数。
3. **原生覆盖。** 已有 HIA 库覆盖整数 Program；坐标头的 40 字节 F32 权重仍由 Python 消费。将其原生化需要精确界定连续坐标、舍入、floor 和冷加载身份。
4. **生产接线。** Pair 分裂后当前状态取值与继续运行的 Rust 候选位于 PR #8949。这里的有限构权结果不替代该候选的编译、测试及实际 producer 接入。
5. **收益与知识。** 子模型在本面板增加 10 次完成和 60 次尝试；只有给定费用后才能讨论净收益。目标合同仍由外部明确给出，原始视觉、语言、音频语义与未知任务目标的获得仍是 foundation 层的关键研究问题。

这些工作组成可执行的局部构权机制。开放环境的自主目标获得、跨进程账本、模型代际迁移与长期净效用需要各自的实现和证据。
