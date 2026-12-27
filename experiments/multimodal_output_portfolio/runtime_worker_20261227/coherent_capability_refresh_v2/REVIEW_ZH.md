# HIA 完整能力发现与当前云资源只读观察

## 当前可以据实采用的结论

本轮按一个 manifest 和同一 catalog/installation 完整取得 HIA manifest、backend、language、registry。四份正文均完整返回，`next_cursor=null`；正文身份与预先声明的字节/SHA 一致。已安装 direct backend 是 `hepta.hia.program.direct-linux-x86_64.v1`，不是整个语言理论支持范围的自动执行许可。

正式 qiqian Colab 和 Kaggle evaluate 各执行一次，并保存独立 normal 请求、START、终态、两流原字。随后在根允许的明确连接调查范围内，仅执行了一次 Colab inventory 和一次 manage help。四个作业均正常 exit 0、complete/durable，无自动重试、超时、取消或账号轮换。独立保存原件核对共 **156 项通过**。

Colab 当前具备认证与 T4 STANDARD eligibility；最初 evaluate 观察 1 个 runtime，报告需要显式绑定。随后 inventory 返回 0 个 runtime，因此没有取得可安全绑定的现存 runtime ID、归属或空闲状态。没有猜 ID、采用未知 kernel、创建/重启/停止任何 runtime。两个时点之间为何变化保持未知。Kaggle 本次仍为 `HTTP_ERROR`、`authenticated=false`。这些是实际新观察，未用历史失败替代当前观测。

## HIA 文档、安装与数值边界

|项目|实际身份/范围|
|---|---|
|manifest catalog|`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`|
|backend installation|`929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`|
|worker|`7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`|
|backend|direct Linux x86-64；`x86_64-unknown-linux-gnu`|
|primitive schemas|v1–v8|
|composite registry schemas|v1–v4|
|指令|50 项；整数、位、布尔、buffer、owner/loan、chain、内部 call|
|外部 ABI|整数/布尔 scalar 输入；至多一个 scalar 或 unit 返回|

registry/backend 没有列出浮点 primitive、tensor、tanh/exp 或当前四模态 C0 的直接入口。因此不能把本次发现写成“当前全浮点 NDU 图已能直接作为 HIA primitive 编译执行”。字节容器承载 F64 数据与具备经准入的浮点运算语义是不同合同。已有单独冻结并验收的 Rust/native C0 路径仍需使用其原来源、ABI 和会话准入，不能仅凭新 manifest 的 hash 替代。

完整语言文档还包含更广的解释器、LLVM、实验 shadow 和跨架构说明。本次明确保留两个文档口径不一致：

1. registry 已列 composite v4，但语言 prose/版本表仍称三种 v1/v2/v3。
2. target 表泛称所列目标支持 v1–v8；稍后正文又明确 AArch64/RV64 的 v8 emission 被拒绝。已安装 backend 明确是 x86-64，本审阅不据较宽表述宣称当前跨架构 v8 可用。

这两项是保存文档内部差异，不据此推断编译器一定有实现错误；后续确实选择 cross-target/v4 入口时，应以明确版本的当前接口准入核实。此次没有发起编译、native 调用、部署或科学任务。

`instruction_catalog_sha256=ca5e51df74cd7cc7ad8eeb1354c98a403f1278a115c9016ccb88ca0a627f7f10` 属于指令目录身份，不能因其不同于 manifest catalog 就误判跨版本。`SAVED_DISCOVERY_VERIFICATION.json` 保留各身份域、完整分页闭合与文档摘录位置。

## 四次正式只读 normal 原件

下表时间均为原返回中的 UTC 时间，不表示另一次刷新。

|角色|job|完整 stdout/stderr|原观察|
|---|---|---:|---|
|Colab evaluate|`1a2b6d5df3c-d253-3c70b`|735 / 0 B|2026-12-27 09:30:00–25 UTC；authenticated、profile binding ready、T4 eligible；ready=false，唯一 blocker 为 existing runtime requires explicit binding|
|Kaggle evaluate|`1a2b6d5ef18-d253-3c70c`|457 / 0 B|2026-12-27 09:30:04–07 UTC；HTTP_ERROR，ready=false|
|Colab inventory|`1a2b6da86ac-d253-3c7a5`|1,737 / 0 B|2026-12-27 09:35:12 UTC；assignments=[]、count=0；T4 STANDARD eligible|
|Colab manage help|`1a2b6da8ec2-d253-3c7ac`|1,207 / 0 B|正式 bind/create/reconcile 等入口说明，未执行这些动作|

evaluate 使用已读入口 `/home/qian-qi/.local/bin/hepta-compute`，参数固定为 `evaluate --provider <colab|kaggle> --account qiqian --accelerator T4 --timeout 20 --json`；每项 normal 上限 270s、CPU 50%、2 GiB、nice 15。inventory/help 使用固定 qiqian 的 `hepta-colab-account` 正式管理入口，normal 120s、CPU 50%、512 MiB、nice 15。

已读取入口及相关路由源码/帮助，未扫账户目录或凭据正文。管理帮助声明固定专用 session 和不采用/重启/删除既有用户 kernel 的边界。当前 inventory 没有运行中对象，故“只建立已有 runtime 连接”所需的明确目标缺失；这不是再次要求用户授权，也不是把 eligibility 误写成已分配 GPU。

当前结果支持下一轮优先通过正式 Colab 流程冻结具体资源和环境合同。它不证明一定能分配，也不允许自动把现有 ROG 冻结实验迁到未验收环境。正在执行的 A/R/B 仍按其原 ROG 合同完成；本轮没有启动训练或新科学、没有更改认证或账号、没有绑定/分配运行时。

## 原件与使用范围

`HIA_*.original.*` 是从完整发现返回提取并核 hash 的原文；`*_tool.json` 保留原服务返回。`NORMAL_OBSERVATION_REVIEW.json` 核对四个独立 request/start/status/logs 的 job、参数、offset、eof、hex 字节、normal 两流长度与完整落盘状态。原 inventory 含账户元数据，正文说明不复述邮箱，也不包含凭据。

`repo_audit_colab_current_binding_v1` 保留 inventory/help 和明确路由源；本目录保留 HIA 和 evaluate。所有原件位置与字节身份在最终 handoff 中列出。报告没有把正常 exit 0 等同于资源 ready，也没有把旧历史 cloud CPU 成功等同于当前 qiqian T4 已可运行。
