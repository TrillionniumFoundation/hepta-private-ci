# 历史 Laya 激活重放的准入范围校正

## 判断

固定的实际 guard 与 resident 源码没有把 prospective forward calendar 声明为所有历史 snapshot 推理的统一门。现有 `supervise_capture.py` 把该 calendar 作为纯旧 TRAIN 只读重放的硬拒绝条件，范围过宽。应保留这次实际拒绝及原脚本，另建清楚命名的 **OFFLINE_HISTORICAL_REPLAY** 研究 profile；它不是修改原 trainer/evaluator 的规则，也不是给当前候选申请新训练或未来评价资格。

这个判断来自完整调用路径，而非仅依赖一段注释。资源门仍适用，特别是实际观测的 full-memory PSI avg60=0.44 超过原上限 0.1；重新确定 calendar 范围不会把这项真实资源拒绝消除。没有在本审查中执行 GPU，也不把过去任何时刻的资源健康沿用为新的准入。

## 已绑定源码中的三个不同阶段

| 阶段 | 实际调用路径 | 原门的对象与作用 |
|---|---|---|
| 历史训练 worker 的共享资源 | `Gate.acquire → _prioritize_background(Gate.check) → global flock → 再检查` | trainer 且无 forward_registration 时，明确采用 `HISTORICAL_TRAINING_RESOURCES_ONLY`；原 dataset/因果成熟标签另外在 resident 中验证；当前 live readiness 不由此分支声明 |
| 新候选训练的调度 | `GuardedTrainer.step → queue_preflight → _training_wait_preflight → _training_window_wait → training_forward_window`，`Supervisor.step` 在实际新 job 前再次执行 | 防止立即开始一个最终无法放入完整未来 registration interval 的新候选训练。预览构造新 candidate、训练超时预算、两分钟 lead 和 future trial rule；随后还要真实注册再次检查 |
| 候选的未来注册/评价 | `register_evaluation → _evaluation_plan → calendar_admission → Gate.check(forward_registration=...)`；evaluator 实际 launch 另取 lease | 要求未来 calendar、原 live source、稳定观察及最终实际 launch admission；不因历史重放而获得这类资格 |

`training_forward_window` 的 docstring 将其定义为 negative-only preview，且构造新 candidate/未来 proposal；`next_new_candidate_training_wakeup` 的返回 scope 是 `NEW_CANDIDATE_AFTER_FRESH_DATA_COLLECTION`。配置键 `future_plan_admission_profile` 进入 `_training_window_wait` 和 registrar，而未出现在通用 frozen model load 或 snapshot forward 中。完整 `Gate.check` 对 trainer 的历史数据路径不刷新 current quotes；只有 forward registration 或 evaluator 路径进入原 source readiness refresh。

这不表示原 trainer 可以忽略 calendar：它生产新 candidate，必须保留上表第二阶段。也不表示当前市场 quote 已恢复或未来 trial 已可用。它只说明，本次无 optimizer、无新 candidate、无注册、无订单的旧 snapshot 激活观察，应有自己的明确研究范围，而不借用不发生的 registration 事务。

## 新研究 profile 的必要合同

**保持的准入条件：**

- 完整绑定实际运行中的历史 release、guard source、active original config、原 period identity、当前 requested artifact 与历史 dataset/closed-action snapshot。
- 原 `assess_resources` 的 trainer 资源阈值：MemAvailable 至少 8 GiB，full PSI avg10≤1、avg60≤0.1，swap 只诊断；任何 manual hold 继续拒绝。
- 原 Value priority 的 background trainer 判断，执行前与同一个 global heavy-worker lock 取得后各检查一次；它只是复用原 background 优先级函数，不冒充原 trainer 调度器。
- 同一现存 lock inode 的 nonblocking flock，已有 RUNNING/pending termination worker 则拒绝；不清理别人的任务或锁。
- 原 Landlock/seccomp sandbox、已绑定 HIP runtime、自己的隔离输出、600 秒超时、父进程死亡保护、3–6 GiB cgroup MemoryMax 与最多 150% CPU quota。
- 全部 PRICE/ACT 历史输入身份检查，真实 pre-hook 输入，原数据与参数未修改检查；GPU 前后保留原始输出与失败证据。

**不提出的请求：**

- 不调用 `Supervisor.step`、不创建/保留新训练行、job、候选 manifest、evaluation trial 或 forward plan。
- 不刷新 live quote，不宣称当前 source readiness、prospective evaluation 或 owner role。
- 不使用新样本，不把历史重放结果算作 holdout、部署门或性能改善。
- 不修改既有 service/config/guard/calendar，亦不新增自动重试或定时续研。

报告应把 `role=OFFLINE_HISTORICAL_REPLAY` 与 `resource_threshold_profile_source=trainer` 分开。原 controller 的 `HOLD_NEW_TRAINING_FORWARD_WINDOW` 保留为观察到的**新训练调度状态**，不作为这个独立旧重放 profile 的拒绝原因；同时明确其源未被改写。

## 原拒绝记录的处理

已执行的 preflight 仍按原样保存：它确实输出了 `HOST_FULL_MEMORY_PSI_PRESSURE` 与 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`，并且没有导入 Torch、读取 base payload 或初始化 GPU。新的范围说明只纠正第二项被解释为本次旧 snapshot 必需门的推论，不改写原数值、源码、request、exit code 或日志。

新的 profile 应独立冻结 source/request/protocol，再经过独立静态审查。只有当前真实 resource/manual-hold/priority/source/lock/sandbox/cgroup 检查全部通过后，才能按既有授权启动一次固定输入捕获。本文本身不授予运行资格，也未执行 GPU。

## 固定来源

- 实际 `resident_resource_guard.py`：65558B，SHA `2eb29494f25e7c94c7d9b109e36479e01044c5d5e846aee252634f97ebea1cc7`；重点函数 `Gate.check`、`Gate.acquire`、`guarded_trainer_class`。
- 实际历史 `resident.py`：53781B，SHA `d22c7401fc4f22e350eb38f2334f1f8f7db690e2ebd3d9091e2adb80c8a546c7`；重点函数 `training_forward_window`、`next_new_candidate_training_wakeup`、`Supervisor._training_window_wait`、`queue_preflight` 与 `step`。
- active original config：30426B，SHA `ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527`。
- active guard config：SHA `b6760d5a84266efc7e70e174a4b87139763fc59d824f6b42839cfb172b5334e0`。
- 已执行旧捕获预检：2562B，SHA `e45122510d80f6e1190f75528bcf9056cc8d0a792d857322ee5e1dc5110734a5`。
