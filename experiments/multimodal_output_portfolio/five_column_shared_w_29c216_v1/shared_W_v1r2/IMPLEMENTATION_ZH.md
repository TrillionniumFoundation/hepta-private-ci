# 可执行接口与原源码映射

## 新文件

| 文件 | 实际职责 |
|---|---|
| `sw_contract.py` | 新 profile/key、两阶段硬资源、固定 trial 返回计数 |
| `sw_sources.py` | 完整新源 inventory 与原 same-point/provider 算法逐字准入 |
| `sw_admission.py` | 新阶段 root origin review；不猜全局首跑，不借原 F/R normal |
| `sw_baseline.py` | 原 RESULT/INDEX/BINDING 与六个实际 compact graph join |
| `sw_environment.py` | 新 cached-only 执行环境；原 preparation/full shared inventory/39包/11源 |
| `sw_proposal.py` | 五次原 aggregate_column、完整五列、一固定 blend/1⁄16/F32候选 |
| `sw_cached.py` | 两旧完整 F cache、八新 Linear/pool、新值票据及原观察绑定 |
| `sw_project.py` | 有界 project 主体及完整候选文件输出 |
| `sw_trial.py` | 两个新 embedding→真实 GC→72seal→旧目标→whole J4H |
| `sw_accept.py` | F64词的精确有理差/一次初始四H门；不冒充实数区间 |
| `sw_load.py` | 原 observed/checkpoint/fee/worker 接线与完整返回账 |
| `run_once.py` | 独立 normal 入口、绝对 close-first 终止、完整保全 |

## 原件复用与最小变动

完整 `dependencies/same_point` 是 MF58b6…的原件，内部原 GC、GH、active、Joint、paired 和 projection reference/desktop 原封继承。没有修改这些调用的签名、已冻结源、old ACK、native handle 或实际目标。

`eg_replay_sum.aggregate_column` 是此前已有库函数。本包第一次提供调用它五次的有限 outer：读取十 R 原资料与旧 point，保存全部列和求和返回，在同一资源期限内保全，不把共享两行求和误作新的平均。

旧 `ep_replay.run_saved_projection_vjp` 要求原 W、hidden 和五个 pool 字段原字相同，故**不能**将新 W 塞入它。这里新增 `sw_cached.project_pair`，保持计算次序，但产生新 schema/ticket；原 replay 同点门完全保留。

旧 `ep_boundary.admit_for_ndu` 只承认原 fresh-F schema，故也不伪造该 ticket。新增 `sw_cached.admit_for_ndu` 先核新来源/actual project pin，再调用原边界的实际 `natural400_media` 源 pin 和 packet 类/观测字节门，返回完整 read-only (1,4,768) F64值。原 `modal_execution.prepare_root`、实际 input/initial 两路、GC真实物理/active/current raw/output、budget 与 CE/C0 均原字不变。

`sw_trial.run` 原值计算没有任何 backward，也没有 reset/replay 旧 live tape；同一个新 GraphTape 的五个完整 scalar columns 计算后按原 `finish` 释放。它保留旧真正生成字段，而非构造 fake Frame 或单独相加两个图。

## baseline 所需实际来源

`baseline` 精确包含：原 point `RESULT.json`、`run/evidence/INDEX.json`、`run/BINDING.original.json` 的 bytes/SHA/path，以及 evidence_root。

选读六件是：fixed_profile、native_actual_binding、actual_same_point_objective、complete_same_point_return、两份 `gc.J.row`。后两者提供完整原 Fraction fees；fixed_profile 提供全部原23/kernel字与旧11身份；native binding 保留实际binary。原 BINDING SHA 必须等于 point run_identity，并提供原环境/observed/checkpoint/targets来源。

这不代替 root 的旧正常结束/全档/完整 typed 准入。所有原件仍按原来源保留，新增 selected reader 仅给明确的语义 join。

## project 所需实际来源

`stage_input` 包含 `replays`（五列各两份 store/journal/gradient_reference）和实际完整 preparation binding。两个旧 F 的 store/report/journal 从 point 十票据提取，不另接受任意缓存。每个 R 原 reader 会复核它真正消费的 F/seed/tensorwords。

真实准备环境校核采用原 desktop preparation reader 和全 shared inventory；当前 cached 计算不调用旧 forward/replay 的 unit_config，不取用其请求 key。新 outer 正常请求由本包独立 source/key/资源和 root review 固定。原 F/资产来源已经由真实 F origin gate 核定，新计算无模型加载或资产 body 使用。

## trial 所需实际来源

`stage_input` 包含已实际成功 project 的 RESULT、两个新 tickets、候选 W 文件，加同一 observed/checkpoint/三target-export/native binding/worker资格/当前NDU环境。其正常结束和全档需 root 新独立准入。

两行原 W 严格相同；新两个 ticket 同一 trial_W 与新 run。原11/23/kernel完全不变；完整费用行逐字语义相等。读取旧目标 export body 仅发生于新72seal后；但此前训练梯度已包含已曝光目标信息，这不是 holdout 或新的保密目标。

## 目前明确没有实现/声称的部分

- 不改变 foundation towers；没有 tower 参数梯度或新模型全参数 optimizer。
- 不求 hard argmax/codec 的变化梯度，不用 straight-through，不把有限差分绝对门当全域证明。
- 不把均值 blend 当 Pareto QP/Farkas 求解结果；不承诺 common ascent。
- 不对原 raw J 提供全实数包含区间；词接受是独立明确语义。
- 不执行新R或下一迭代；如需要 trial 后继续训练，应对新 profile 再立真实同点反向接口，不能把原 R ticket 指向新 W。
- 不自动安装新 W，不改变任何 refs、旧源、原 checkpoints 或 actual。

## 后续执行次序

source/同行/root准入 → 两F及同point/十R完整实际 → project一个normal及独立完整读回 → 若CANDIDATE才trial一个normal → 完整读回比较 → 保存接受或阴性。

全部数学体均由 root 唯一执行。本交付的 metadata/AST/source identities 只证明文件与语法，不是这条数值链通过。
