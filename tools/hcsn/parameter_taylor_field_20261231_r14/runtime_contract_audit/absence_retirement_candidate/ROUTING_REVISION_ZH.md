# 325d 的旧生命周期路由缺口与隔离候选

## 已发现的问题

source_model 只读核对发现：325d 的新 manager 内虽然有保留分支，但 scoped dispatcher 只接三个新命令，其余动作委托原 5f70 外层。原完整链会使用未认识 current_resource_absence_v1 的旧 manager。旧 _record 不拒绝这个未知 phase；同 key 的 create、bind 和 reconcile 可进入旧 _reconcile，release/close-unstarted 也存在旧路径。因此不能把候选 manager 的内部检查推广为实际正常入口保证。

这是一项源码接线反例，没有部署过 325d，也没有实际发生所描述状态覆盖。旧阶段链、SOURCE_CHANGED/POST_FAILURE_EFFECT_UNKNOWN 拒绝与原科学 UNKNOWN 均保留。

## 最小修订

只改独立 retirement_dispatcher.py、其独立 policy 和 launcher 的源码 SHA。十份 Python 中其余九份、完整 control/runtime 清单、全局 release-map、所有旧 dispatcher/registry/allowlist 逐字不变。ROUTING_QUARANTINE_TRANSFORMS.json 给出七个顺序字面变换；复建新完整 dispatcher 必须逐字相等。

精确原 R14 标识形成一个静态入口隔离范围。匹配实际 argv 的整值或 --option=整值；再用原固定 parser 判定 account/action。只有原账户的 manage/run 受此隔离。其他请求仍调用旧 dispatch_plan(argv)，argv 不改。

| 入口 | 候选行为 |
|---|---|
| 三个新维护命令，所有原身份与顺序精确相等 | 原 source/config/ledger/control/auth 检查后进入新维护 |
| 原 R14 key 的 create/bind/reconcile/release/close-unstarted/stage 等旧动作 | 在旧 dispatch_plan 或 manager 之前拒绝 |
| 原 R14 job/key 的 run/status/read/fetch/submit 等旧动作 | 同样拒绝；需要现有原件时用独立只读文件运输 |
| 其它 request/key/job 或其它账户 | 原 argv 原样委托旧入口 |
| 新命令身份错、policy/旧配置/runner 变化 | 拒绝；不构造缺席或终态 |

拒绝不会调用 provider，不修改 manager phase，也不声称缺席。配置加载或完整源检查失败也不得退回旧入口放行。

## 并发与范围

若只“读到新 phase 才拒绝”，读后至旧代码实际修改状态之间仍有窗口。因此隔离从新入口实际激活起一直成立，包括尚未 plan、PLANNED、FENCED、PENDING 与 RETIRED；不读取可变 phase 来决定放行。正常和 manager 的持久 future fence 仍是终态必要条件，入口隔离不替代它们。

合同只覆盖经审查、实际激活的正常入口。它不阻止具有相同 UID/root 权限的人直接加载旧文件，也不证明激活前已启动进程结束；这些均不能被当前静态修补掩盖。当前 0 激活、0 provider、0 科学重放，原 worker/管理请求仍按原身份独立核验。

## 待资格

离线资格须走实际 dispatcher 选择并带保留原 parser；不能只直接调用新 manager。须包含旧 325d 选择旧入口的反例、修订后拒绝原 key 的各生命周期动作、等号/前置选项、其它账户/请求原样委托、新维护精确准入和 source/policy 变化拒绝。假 ledger/账户/provider 边界必须明确，不能把离线结果称为已部署或真实缺席。
