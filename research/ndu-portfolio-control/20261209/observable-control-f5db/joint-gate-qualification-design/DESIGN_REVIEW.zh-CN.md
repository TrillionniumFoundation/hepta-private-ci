# 从已有联合门接线到独立 8-root 神经资格

## 实际缺口

已读原 `ndu-neural-joint-gate-b388` 的接口、runner/admission、完整 callback、
seed issuer/validator、parity、controller、native readback；同时核对 a733 的
`joint_gate`、proper-risk/QQ 实现、原 positive-RR shape/values、study admission
和固定 FIT 选择。这里没有把源文件枚举称为逐行全仓审计。

已有 callback 已实现两个模型各四个独立 root、预先发出全部 shape/seed、
三次 shared 后 STOP、所有 8 root 交付后再读全 Q、四个 `(0,0,0)` 风险路径、
真实 native 输出与原 RR valuation。主门 controller 已有持久 family/candidate
claim 和下取整资本算法。因此无需重写神经树或数学风险定义。

现存目录缺少 `SOURCE_MANIFEST.json`、`PROTOCOL.json`、`REGISTRATION.json`；
原 runner 在完成 3-mask parity 后便准备 proposal 并调用主门，却没有把接口
要求的独立 8-root/full-QQ 资格作为 alpha reservation 之前的强制条件。

另有两个可实际复现/定位的启动阻断：map verifier 无法读取原 a733 list
manifest；native_root 内嵌 visit 的 gzip `stream` 局部变量遮蔽外层 issued
stream。前者已有纯 Python 原函数失败记录和修复后 11 个组件结果；后者由
独立 peer 定位，已用最小两行 fork 与闭包绑定回归修复。两个原文件都未改。

## 新的最小实现

`joint-gate-qualification-f5db` 保存 16 个原神经接线文件与 12 个原数学文件，
并增加如下职责明确的小模块：

| 模块 | 作用 |
| --- | --- |
| `manifest_validation.py` | 显式区分 map/list schema，逐成员验证原 hash/byte 及成员集合 |
| `qualify.py` | 固定同后端恢复、一次性资格 claim、3-mask parity、一个 OS 资格 block、原 callback 与全部读回 |
| `qualification_readback.py` | 核实际 operation 目标顺序，重新构造完整 Block，核全部 RR/Q/QQ 与来源/shape/seed 负控 |
| `native_readback_fork.py` | 只修原 gzip 局部名遮蔽，保留原全部 native interval 和媒体重算 |
| `admit_qualification.py` | 后续主门可调用的只读强制前置；另行固定结果与 inventory 两个 SHA |
| `manifest_components.py` | 11 个无 NN 的 source-schema 正/负回归 |

新执行源、PROTOCOL、PLAN 和资源 REGISTRATION 已封存。SOURCE_MANIFEST 为
`ba7e59c25c30ade25bafd3131d1ab418474544b09467ab2d08c302a65d96107c`，
42 个成员加 manifest 共 43 文件，297,583 bytes。完整 peer 在上级
`JOINT_GATE_QUALIFICATION_PEER_REVIEW.json`。正式启动仍以 root 对封存入口、
资源和 claim 的审阅为前提，封存时未运行这次 NN。

## 没有更改的科学身份

候选仍是原 FIT 在 confirmation 前固定的 `cv_fixed_risk-seed202612091801`。
FIT 没有 eligible 候选，采用原先已声明的 minimum-risk fallback 只产生 proposal。
新程序不会从后续确认或资格分数重选，也不会改变 rho=13/20、tau=0、cap L=4
或后续主门 2048 blocks。

原 full model/Adam/dual checkpoint、前序完整 101-job 结果及固定数据，均通过
原 study 准入在 AI395 的原 CPU float64/grad-enabled 环境恢复。仅改变当前
orchestration 所必需的 manifest 校验与独立资格步骤。当前 Kaggle 的
common-primal owner 属于另一 profile；它的成功不替代原数学门的前向 law。

资格前有独立持久 claim，后有独立 FREEZE 和唯一 OS issue；alpha reservation、
Capital 更新、主门输入和 optimizer 更新均为零。抽出的全部 RR 人口先固定，
任何失败保留完整原前缀，不重抽、不只保留成功分支。

## 实际启动依赖与下一道边界

结构化完整 argv 见 `EXECUTION_COMMAND.json`。已有私有输入不需上传：使用原
AI395 数值源、CV 源、positive-RR 源、training-v5 源、960-update study 源，
以及原 ancestors/data、完整 RR 资格和 study 目录。精确路径与 SHA 随 source
包 `BACKEND_INPUTS.json` 保存。资源入口采用 8 GiB 可用内存、32 GiB 空闲盘、
100,000 inode 储备；平台单进程 12 GiB、CPU quota 200%、1800 秒 child timeout。

只有实际一次执行完成且完整原件读回通过后，后续主门才可把该结果/原始
inventory SHA 固定进自己的新 protocol。它还需在 alpha reservation 前调用
只读资格准入，保留同一 generation/model/backend/input/objective 绑定，再写
新的主门 FREEZE、抽全新 primary issues。新资格不自动启动这一主门。

该资格闭合的是具体执行与读回接线，不证明数值程序全定义、原合法 seed
碰撞总可测量、OS 独立性、随机 STOP 扩展、全局优化或自然数据泛化。数学可
确认空间的独立分析位于上级 `joint-gate-readiness-theory`，其参数没有因旧
native-risk 分数不利而改动。
