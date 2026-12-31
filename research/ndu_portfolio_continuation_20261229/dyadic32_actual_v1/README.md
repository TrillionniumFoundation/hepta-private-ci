# Dyadic 端点投影：固定 24 + 8 次实际资格

## 已完成的范围

本包保存同一请求 `ndu-dyadic32-ca8ebade3ce1-v1` 的首次科学执行和全部 199 个原归档成员。ROOT 已接受固定 24 个候选调用与封存后的 8 次原 backend.validate 调用；完整源、输入、事件、结果、封存及退出记录保持原字节。

这是一份合成输入的有限资格结果。旧 `SOURCE_ONLY`、待审和 `DENY_ALL` 字段是原件中的历史状态，未被追改；后续具体授权与实际接受记录分别保存在 `reviews/` 和 `lifecycle/`。

## 实际计数与资源

| 项目 | 原记录 |
| --- | ---: |
| 候选调用 | 24 |
| 合法返回 / 预期类型拒绝 | 8 / 16 |
| 封存后 backend.validate | 8 |
| Work.finish | 8 |
| directional_moments | 0 |
| 候选 / backend 逻辑尝试 | 54,367 / 2,416 |
| 逻辑尝试合计 | 56,783 |
| 资格记录断言 | 30,415 |
| 调用事件 | 66 |
| 候选封存 / 后验封存成员 | 74 / 17 |
| 科学文件 / actual 文件 | 104 / 109 |
| 原归档成员 / 字节 | 199 / 4,337,452 |
| 科学耗时 | 1.678380973 秒 |
| 包含科学阶段的 driver 耗时（receipt 前） | 2.628546197 秒 |

两项耗时是包含关系，不相加，也不代表完整物理费用或 owner 成本。实际 Python 为 3.12.3，单 CPU affinity；每进程地址空间上限 512 MiB，科学单文件上限 2 MiB。原科学子进程 exit 0，完整进程树 ECHILD 静止后收取。没有得到聚合 cgroup 内存证明。

## 原失败与显式恢复

原首次 execute 作业 `1a2cadf2a68-13a23-2224` 为 failed / exit 2，错误 `BOOTSTRAP_OPERATION_FAILED`；原 collect 为 `REQUEST_NOT_EXECUTED`。这些记录没有被改成成功。原控制器读取显示 PLANNED，effects 和 receipts 为空，未有 adapter 绑定；被控制器抑制的原异常类型仍未知，没有事后重造错误栈。

ROOT 另行批准了同一 request、同一 source/RUN/profile 和原未延长 lease 内的一次零副作用恢复。恢复前重新核验相同的无副作用状态。恢复作业 `1a2caea4988-13a23-22a9` 完成后，原请求实际 submit 次数为 1；全路线科学执行总数为 1。随后原 collect 作业 `1a2caec46ac-13a23-22ce` 达到权威 succeeded / exit 0、COLLECTED，且自有 runtime 正常释放。

这次恢复有单独、预先冻结的授权与记录，不是自动重试。旧 UNKNOWN 请求没有被重放、绑定或释放。详见 `lifecycle/EXPLICIT_PRE_EFFECT_RECOVERY_V1.json`、`FRESH_RECOVERY_GATE_V1.json` 与 `PUBLIC_LIFECYCLE_V1.json`。

## 文件组织与独立读回

- `originals/`：全部 199 个原归档成员，包含 67 项科学源、运输源、前置证据及实际输出；保留原归档相对路径。
- `reviews/`：ROOT 最终接受、357 项交叉核对、Runtime 965 项完整读回、具体 RUN 审阅及 General 的结果检查器独审。
- `reviews/history/`：ROOT 早期元数据读取器因旧缓存缺少 lines 字段产生的误报及更正；候选源码未因此改变。
- `lifecycle/`：安全生命周期投影、明确恢复授权和 fresh gate；私有控制器能力、nonce 与会话端点保留在私有归档。
- `delivery/`：原 delivery、平台两个日志及原返回容器身份。两个原 ZIP 仍在完整保留包中；Git 中逐件发布其展开原字节，避免再次复制容器。
- `PUBLICATION_MANIFEST_V1.json`：逐路径字节数、SHA256、Git blob 及原件来源。

原件中的 `.bin` 和 `.wire` 是固定合成资格输入及规范字节表示，按二进制原样保存。出版没有重新执行候选、fixture、backend、矩阵计算或审核器。Runtime 已核全部 ZIP CRC 与成员 SHA；ROOT 独立读回关联了 357 项源、事件、封存、权威退出和正常释放事实。

完整私有保留包 `DYADIC32_COMPLETE_RETAINED_V1.zip` 为 1,337,017 字节，SHA256 `447fa1c3cded1c6a7c8f6c8eda76d08dd287ef02ac8c03f8c36c1975617a82b5`，已保存在 Library。它还包含原失败与控制器私有回执；本次公开清单不含 `private_control/`。

## 仍然没有闭合的主张

实际接受仅覆盖预声明的 24 + 8 调用。自然多模态校准、物理费用、总宿主成本仍为 null；`q_floor_verified=false`、`rust_joint_count_law_qualified=false`、聚合内存验证为 false，上游验证状态仍为 `DENY_ALL`。这份结果不证明自然 encoder、完整基础模型、原生 count 接线或整个仓库的所有阻断已经闭合。

ROOT 最终接受原件为 `reviews/ROOT_ACTUAL_ACCEPTANCE_V1.json`（SHA256 `0648e04f8d375125b44f95f34234763d12115051797de1fd6b47d5b56d636acd`）。原源码数学门与一次实际资格的边界分别保留。
