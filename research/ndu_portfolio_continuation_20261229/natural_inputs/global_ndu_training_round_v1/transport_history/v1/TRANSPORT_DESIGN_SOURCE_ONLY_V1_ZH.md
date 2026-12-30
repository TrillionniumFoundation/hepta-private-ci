# 四臂训练运行包装：SOURCE ONLY 设计 V1

本文件不授权运行。科学参数、训练步数、数据、阈值与失败结果由最终科学 freeze 确定。运行环境必须先有实际观察及相应迁移资格；当前不生成伪装成已冻结的 RUN，也不载入任何权重。

## 1. 固定输入与执行树

原开发数据目录为 /home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/global-ndu-development64-20261229-v1。十四件含 INPUT_MANIFEST.json，共 3,248,049 B；manifest 为 90,792 B，SHA256 c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b。builder 只读取、验证及复制原始字节，不解析 PT，不归一化像素/PCM，不执行模型。

独立薄入口 → 独立 OS driver → 独立 Linux subreaper → 一次科学入口。当前可参考的科学 source freeze 为 672391b0ed4fab57edc8070bbd5fff15ecd7c0f5a464a0b9a4452d0d3aa499f9；最终 builder 必须显式读取经过根审的新 source/config 身份，不能静默使用此参考身份。源码总量、全部 canonical 路径、入口和依赖分别前后逐字核验。

资源为一颗实际 affinity CPU、Torch threads1/interop1、逐进程 AS16 GiB，科学内部活动 450 s，完整科学树 540 s，外任务 600 s。原 ff8dcce9… supervisor 保留逐字历史；仅将其配置校验上限 240 改为 540，并保存新源码及精确 diff。ECHILD 后才读日志、hash 或归档；静止无法证实时仅保失败回执，不开始可能与活进程竞态的收取。请求 H memory 2 GiB 与实际 cgroup 观察分列，不把 AS 或请求当成 aggregate enforcement。

固定 Torch 版本和 Python patch 由独立环境绑定文件确定；2.14.1+cpu 必须有实际迁移通过回执，2.9.1+cpu 必须匹配原已验证只读环境。driver 不安装依赖，不改变科学条件，不在科学失败后换环境重跑。

## 2. 科学结果白名单

公开结果只接受源代码明确产生的平面 JSON 和有界 EVENTS.000…015.jsonl：
- SOURCE_BEFORE/AFTER、INPUT_BEFORE/AFTER、NORMALIZED_INPUT_IDENTITIES、ENVIRONMENT、BASELINES、IMPLICIT_TRACE、RESULT；
- 四个 ARM.<arm>.json；
- 四臂 × initial/final × validation/test 的十六个 EVALUATION.<arm>.<phase>.<split>.json；
- 可失败的 FAILURE.json，以及 child cwd 中的 TRAINING_BOOTSTRAP_FAILURE.json。
这些名称按固定四臂生成，不能按文件扩展名放行任意内容。

正常私有 PT 为 28 件：CURRENT 四件、GRADIENT_POINT 四件、GRADIENT 四件、FINAL.<arm>.<kind>.<split> 十六件。相应 .pending 与普通失败残件保留；任何未列文件始终私有并使正常完整性门失败。原十四输入也仅进入私有归档。不会把 private Tensor、原始媒体、权重或数据库嵌入公开源码或公开结果。

## 3. 归档与正式输出数量

正常 28 PT 的逻辑 Tensor 字节静态推导为：
- CURRENT：12,824,064 B；
- GRADIENT_POINT：12,824,064 B；
- GRADIENT：12,697,120 B；
- 最终留出预测及长度/误差：20,008,960 B；
- 合计 58,354,208 B。
这不包含 PyTorch 序列化头、JSON 字符串或失败残件，不能当作实际文件尺寸。每件真实科学 PT 由 Evidence 的 4 MiB 门约束，整个保留私有集合门为 64 MiB。收取仍需测量实际字节。

为避免预声明未知数量的文件，拟输出固定 4 个公共运输 ZIP volume、24 个私有运输 ZIP volume 和 1 个完整 artifact manifest，共 29 个用户 regular files；平台自动两件另列，总 31 ≤32。每个 volume 包含原完整归档 ZIP 的一个有界连续字节片，或在没有该片时是明确 unused 的空 ZIP。空 volume 不是科学样本、Tensor 或成功证据。manifest 必须给出每片原始范围、实际 SHA/bytes、外层 ZIP SHA/bytes、使用状态和原完整归档重组 SHA；原完整 ZIP 在隔离工作目录保留。

单 volume 最大 4 MiB，字节片预留 ZIP 目录开销。原档 CRC、逐成员 SHA 与原文件、完整分片重组 SHA 均实际核验。总交付含全部空/非空 volume 和 manifest ≤96 MiB。若压缩后公共字节超过四个 volume、私有字节超过二十四个 volume、实际总量超限或文件不完整，保留原件并报告交付失败；不删失败结果、不加第二任务、不增正式 profile 限额。该设计需在 operator 对正式 regular-file 合同的只读确认后冻结，不能预称已被云端接受。

## 4. 成功与失败分别报告

科学 RESULT 的 passed、execution_complete、四臂是否实际获得更新、留出效用变化和基线比较分别保留。训练更新失败、留出下降、语音不及静音均不由运输修正。运输只验证原声明容量、输入/源不变、一次入口、树静止、全部可得原件和归档身份。

正常科学上限为 3,328 个 B8 预测、384 次模型 backward、207 个标量根、28 次隐式 backward、24 个接受更新；实际可因提前接受/停止而更少。未知失败工作不填零。运输不声称训练成本等于 forward MAC，也不声称实际更新代表全局网络最优或共同语义多模态训练。

## 5. 尚待最终绑定

科学 source freeze 与根审身份；单一环境实际回执/迁移门；正式当前路由；新 supervisor 与完整 driver/helper/child/builder 源审；最终 source.py/PACKET/RUN/manifest 的逐字身份。全部完成后由 runtime_compute 唯一执行一次，本阶段只准备可复核源码。
