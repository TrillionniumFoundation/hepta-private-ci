# 实际安装 Colab 契约审阅：transport v3

状态：已完成本地只读源码审阅与离线 fixture；没有远端执行。参考 hepta-runtime@818d86257d05f859e81ceff25f2f86e8f78e9d4c，实际为 private-inputs-process-v1 release；两者来源不可混同。

## 差异

| 文件 | 实际变化 | 普通 owner 分支 |
|---|---|---|
| shell wrapper | 固定 17 行入口，核系统 Python/dispatcher SHA，exec Python -I -S -B | 需分别固定三身份并执行原 wrapper |
| release_dispatcher.py | schema 2 增加 manage-only control closure；submit parser 增加 private flags | run 仍按原 ledger/runner 路由；本轮禁止 manage/private flags |
| account_launcher.py | scoped profile 新增 resource_profiles 校验，private flags 绑定检查 | 原 legacy profile 接受，原身份/phase/session 门保留 |
| hepta_colab.py | 可选 private_input_json，有 snapshot 才用 schema 2；public_job 新增 private_inputs | 无 flags 时原六字段 schema 1 payload；本轮要求 null，不调用 _stage_private |
| remote_runner.py | strict resource validation；private payload 才走 stage_* | 原 120 秒及 32/8 MiB profile 合法，普通独占 job/work/receipt 语义保留 |
| resource_profiles.py | stdlib 常量/函数，缺 selector 继续 legacy，显式合同严格匹配 | 不分配、不修改原 profile |
| colab_private_protocol.py | stdlib/常量/class/function，无执行入口 | import 无文件/provider调用；普通分支不使用 staged input |

四份主文件 diff 已逐项查看；新增支持模块顶层 AST、ordinary submit/run 路径已独立核对。SDK close 新增 runtime=None，在 stop(shutdown_kernel=False) 后清除本地引用，不释放 kernel。

精确源 SHA 在 PROTOCOL.json，已对实际 readback 重算。root 的只读 READONLY_PLAN 记录 selected release=private-inputs-process-v1、reason=verified_key_absent、provider_execution_performed=false；这不是 owner 执行证据。原 _verify_release 仍检查全部 Python closure、拒绝额外可执行模块并核 SDK interpreter，v3 没有跳过此门。

## 前置证据

v2 STOPPED SHA a6af56a58ae21e3076aa6f9b56b047b06300d08bdd21be00b11f38070b165c46；LEDGER SHA e819031a27646405485b47951836903e32f5aed279bdb0c36bd610a18c9bfc8b。仅三事件 supervisor_started、initial_deployment_attached、session_stopped，零 commands/keys、空 identity。v3 在任何命令前重验并复制这些固定证据，而非猜测没有旧云任务。此事实仅适用于该 v2 运行，不授权重试未来未知 v3。

## 离线检查证据

validate_observed_contract.py 首先核实际源码 SHA；不访问真实 config/ledger，不调用 make_plan、SDK 或 wrapper。临时真实 SQLite 的 Ledger/Engine 方法及内存 provider double 验证普通 schema-1 payload、显式 null private inputs、同 key 原身份、未决 session 拒绝、一次 mock execute/close 且没有 private stage。实际 resource validator 接受本轮 profile，拒绝 bool/zero/越界；legacy profile 默认/显式合同接受、改动合同拒绝。实际 dispatcher parser 正确提取 run/inspect-key identity。

七项检查见 OBSERVED_RUNTIME_CONTRACT_CHECKS.json，25 项 transport 回归见 LOCAL_VALIDATION.json。这些证明离线兼容性，不能代替 root 后续 fresh 两 owner 运行回执或科学数值结果。
