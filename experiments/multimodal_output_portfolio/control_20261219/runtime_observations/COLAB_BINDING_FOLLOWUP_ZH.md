# 现存 Colab 的归属、可观察性与绑定边界

## 实际结果

正常入口 `hepta-colab-account qiqian manage inventory` 于 2026-12-19 23:40:44 UTC 观察到：已验证 qiqian 账户有一台 STANDARD CPU runtime，endpoint 为 `m-s-use1b12-3m14bhdzub77z`。正常 inventory 与 readiness 的宿主进程均终态 succeeded、exit=0、日志完整持久化。事实与完整原 stdout 摘要见同目录 `COLAB_BINDING_FOLLOWUP.json`；发布投影省略账户邮箱与 scope 元数据。

该证据证明账户归属，不证明 runtime 属于本次研究任务，也不给已有 kernel 的 busy/idle 或后台进程状态。正常 inventory 只返回账户、资源配额、资格和 assignment 投影。readiness 返回的 ready=true/can_create=true 来自接口能力响应，没有检查已有工作负载，不能据此宣称空闲。

## 当前正常接口能做什么

已只读审阅现行 manage_colab.py 与 hepta-compute 的固定发布源码：

- manage create 支持选择同账户现有 assignment，并将本请求 owned_runtime 记为 false；该路径本次未调用。
- manage bind 会先读取已有 kernel/session 列表，再为新 key 创建独立 kernel/session；不会采用、重启或删除原 kernel。它并不检查所有原 kernel 的执行状态，也不证明没有后台进程或内存竞争。本次没有调用 bind。
- 当前 manage 命令没有独立暴露 Jupyter kernel/session activity 的只读查询。已有 run status 需要已知并绑定的原 job 身份，不能从 runtime endpoint 推出其他任务 job。
- 当前 hepta-compute 对存在 assignment 的账户给出 EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING，plan 仅接纳 ready 候选；execute 还要求本请求拥有 runtime。Kaggle adoption 扩展没有改变 Colab 的这项判断。

当前 compute_base 的实际文件 SHA256 为 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9、115383 字节，与固定研究 blob 7b440647992d6a19747b72552a3be602a9542584 的正文一致。

## 保留的真实 blocker

本次不能从现行只读入口确认原任务空闲，因此保留 EXISTING_KERNEL_ACTIVITY_UNOBSERVED 与正常 router 的显式绑定 blocker。没有把同账户归属或独立 kernel 机制当成空闲证据；没有把静态 readiness 当成已分配计算资源；也没有把缺少可观察接口描述为资源确实繁忙。

runtime allocation、kernel binding、cancel/reset/release、配置改动和新科研 job 均为 0。既有 runtime 原样保留。此前记录的 Kaggle HTTP_ERROR 与 desktop 已验证 Python/Torch CPU 入口仍见 `OBSERVATIONS.json` 和 `REPORT_ZH.md`，本次没有重复科学任务。

已冻结的小型公共源码任务可以在以后正常 evaluate 变为 ready，或获得正常只读工作负载观测与可复用绑定证据后使用 Colab。这里没有为绕过现行 router 拦截改动任何部署或审计约束。
