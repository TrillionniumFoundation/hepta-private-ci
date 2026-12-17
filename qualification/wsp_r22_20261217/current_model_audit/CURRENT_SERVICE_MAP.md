# 当前服务入口与模型身份：2026-12-17 续审

## 直接观察

本次只读探针在 **2026-12-17 06:18:02 UTC** 读取五个先前已定位的相关 PID 的 cmdline、cwd、exe、stat 与 cgroup，并只保留模块名、相关配置和服务角色。没有读取环境变量、修改服务、启动训练或交易；一个先前短期 collector PID 已消失，未把它补写为仍在训练。

| 当时 PID | 模块 | systemd 服务角色 | 实际 cwd release |
|---|---|---|---|
| 3209 | historical_training.resident_resource_guard | heptatrader-laya-evaluator.service | 08082d837b9c… |
| 3298 | historical_training.resident_resource_guard | heptatrader-laya-trainer.service | 08082d837b9c… |
| 3214 | laya_cell.source_readiness | heptatrader-learning-source-health.service | b6d69fd56b20… |
| 2111034 | laya_cell.resident_feed | heptatrader-laya-feed.service | cfd9bff500ea… |
| 1152040（先前 collector） | 本次 PID 已不存在 | 不适用 | 不适用 |

**cfd 是本次观察到的 feed 进程入口，不是仅凭配置即可认定的当前 model-forward/trainer 入口。** 这修正了仅比较 config.runtime_sha256 时容易造成的身份混淆。

## 源码与配置绑定

- cfd resident_feed.py 实际读回 3,958 B，SHA-256 **8a4f2bcf460c82cbf7045edbe8e4770e7a543a00f53609c7b68deaee18f12e1c**。该入口只启动 bounded `laya_cell.shadow_source` collector，维护 source segment 与 feed health；此文件没有加载神经网络或执行模型 forward。
- cfd 配置 SHA **4428063fc149344022ff55e33bfabedac98e7ef5324cd2ccc64a6b6003259bf9**。其列出的 model.py、resident_model.py 也已实际读回，分别为 **bd6aaa54555d14d5cc0332fb77afbf450971dd4531772a5db7a50b0e708ae770** 与 **92757976d19b0c689ac5a39de73c692f97e37d93f81f529fb9e56ca5dc8eb935**；文件存在及 hash 匹配并不证明 feed 执行了它们。
- trainer wrapper 配置 SHA **b6760d5a84266efc7e70e174a4b87139763fc59d824f6b42839cfb172b5334e0**，实际指定 original config SHA **ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527**。后者已读回匹配，指定 runtime release **08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223**，model.py SHA **64bfa801…**、resident_model.py SHA **5d4c0dc6…**，即旧 checkpoint 审计使用的代码身份。
- evaluator wrapper 配置 SHA **7ecd7c2e7d1bb8e651b3139b2bfb83405675bbd64bd57fed1b3ae7155713b9a8**，指定另一个 original config SHA **eba10ebcc1abdfa047144bc9cf252c7a9720c9fc4b2f44d99b9d1787fdf59bb1**。这个 original config 已实际读回且 SHA 一致，也指定 08082d837b9c… runtime；未把 trainer 的配置冒充 evaluator 配置。
- 两个 wrapper 均声明 guard 文件 resident_resource_guard.py SHA **2eb29494f25e7c94c7d9b109e36479e01044c5d5e846aee252634f97ebea1cc7**、trade_authority=false、max_heavy_workers=1。该 guard 文件现已按版本绑定完整读回 65,558 B，SHA 与配置一致。它的 verify_config 校验 original config、所有列出的 runtime 文件，以及 __file__ 同目录 guard 文件；随后将 original runtime/learn 与 runtime/scripts 插到 sys.path 前端。因此不再只靠 cwd 猜测 import 来源。

## 已核对的训练调用链

实际 guard 的 main 在 trainer 角色导入 `laya_cell.resident.Supervisor`；Supervisor 的已读调用片段启动 `laya_cell.resident_launch train`；resident_launch.py（实际 SHA **b4a2e36314138f6a909720180bac33e747ff1e277cfc76456b816c8f08e10760**）在 HIP runtime 验证和 Torch 导入后调用 `resident_train.run_job`。resident_train.py 已完整读回，SHA **cfea96538a918048fa76e6e117f08e932968aca9cf0ef93f4139031bd2bb745d**。Supervisor 的配置绑定源码 SHA 为 **d22c7401fc4f22e350eb38f2334f1f8f7db690e2ebd3d9091e2adb80c8a546c7**；本轮已读精确 launch 调用片段，未将该片段冒充完整文件的重新逐 SHA 验证。

run_job 校验 configured parent manifest 与 base 身份，构造 `ResidentDecisionCell` 并 `restore_parent`，从该 parent 开始每个 job。实际 objective 为 v8：300 秒 observed-future-mid interval CE，PRICE 阶段最多 32 个唯一训练行、4 epochs、64 optimizer steps；epoch 内沿用同一 AdamW，job 间重新初始化。114 个 candidate 文件不能据此解释为 114 次累计更新。

PRICE 阶段可缓存冻结上游特征，但每步重新执行可训练 scorer；v8 的 ACT 另有只更新 ACT 的 closed phase，其输入仍依赖最终更新后的 PRICE 概率。源码明确将重复呈现与独立训练样本分开记录，旧训练行上度量不能当 forward efficacy。固定训练行的 centered Brier 后处理属于另一个输出校准步骤，不能与 common.py 的 raw softmax→ACT 前向依赖混为一谈。

守卫的 value_priority 调度计划和模型训练损失也须区分：配置中存在价值优先级门，不等于此 Laya 图里已经拥有 First-Passage/Reset、Call/Put、Belief、Continuation Q 或 NDU 的解析节点。

## 与实际 checkpoint 的关系

2026-12-17 06:01:31 UTC 的已知候选根目录只读 inventory 发现 114 个 adapter 文件，按 adapter 文件 mtime 最近的实际字节仍是 source **94a8a227…**，其 parent **52adec4b…** 和本轮预算 m1 **b108884b…** 已完整取回。当前正在生成新的 source segment 名称，不等于已经产生新的优化器更新或新 checkpoint。

来源图及六个 Hepta Neuron 组件边界见 FROZEN_GRAPH_MAP.md。此处不把 ACT/ESCALATE 当 Call/Put，不把 PRICE argmax 稳定推广至概率、ACT 或 NDU 不变。后续任何新模型或新 forward 必须重新绑定 source/base/config/import 身份，不污染已经冻结的旧实验。
