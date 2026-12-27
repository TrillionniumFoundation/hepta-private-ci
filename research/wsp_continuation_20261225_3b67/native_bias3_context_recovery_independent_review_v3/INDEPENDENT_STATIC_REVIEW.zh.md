# Fresh context v3 独立静态复核

结论：在本次固定研究入口、原资格与候选来源门的范围内，未发现阻断。此结论只允许根代理继续其审批流程；没有执行新 HIA、编译、Core、native、fixture 或 owned 调用，也没有修改被审源码。

## 身份与差分

审阅版本为 FREEZE.json 10282 B / 81312cdc4dd92a0545a811a2f4a1cc6f4b28479f891ef6a6c144266f7b083115；64 个列入文件逐项 size/SHA 匹配且审后原字不变。fresh_context.py 为 17828 B / 2708ceeb462c39c3fa4c75c28c2a7d8397f43aaccf143d0f39d8c562f5243e3e。RUN、route、FINAL_GATE、PROTOCOL、CONTRACT 五份 v2→v3 diff 与 reference/ 和 entry/ 的原字差分完全相等。原失败、旧程序和批准边界保留。

独立核了实际 NORM_ENVIRONMENT_MANIFEST 中 research_package 对应 service 260669 B / 3da0463280cfa21909c03e90097d12710bb6b785abd7e110577676cb138fab4b、store 21825 B / d51503beefbf043075deb7e626f1810b42d8842a51da21f4f71abddf1a3f0f9e，而非拿另一个当前 Git 版本替代执行闭包。实际执行仍需入口的完整 311/204/121 前后门。

## 实质检查

1. **官方 context 与 receipt 链。** fresh_context.refresh 通过 ToolClient(validate=True) 调用 hia_artifact → hia_context → hia_verify(core_admission) → hia_emit → hia_verify(encoding_check) → hia_evaluate。没有手工重写 context 时间、receipt 或 store row。新 context 仅允许 sampled_at/workload 与原 record 不同，其余预算、安装、目标和 Core policy 必须相等。固定服务的 _context/_verification/_native/_build_inputs 继续校验 retained namespace 与 context/candidate/installation 绑定。
2. **旧 context 和 native 元数据不被覆盖。** 原 context row 连 created_ns/attempts 一并保存并比较；artifact raw/metadata 纳入重复 after 门。store.put 的 content_key 包含 sha256、kind 和完整 metadata，因此相同 ELF 加新 context 会形成不同 artifact row，底层相同 payload 只复用而不覆盖。fresh image 要求与旧 38520 B ELF 全字一致、object reference/hash 一致、metadata 严格只换 context；不接受更换代码实现。
3. **新增工作计数有真实执行依据。** 单例是原 index13 的 short_packet 拒绝例，55/32/32/3168/8 B、status3、原五 buffer 哈希保持。没有对实际 candidate 重新构造 oracle。原 evaluate 路径 baseline/candidate 各一次 reference、各一次 borrowed native；warmup0、repetition1、无 trap subprocess。源中 _hia_emit 一次 _compile，encoding_check 一次 _compile，其余所选 receipt 重绑不重新编译。因此成功路径是 2 Core + 2 borrowed native + 最多 2 actual owned，另有 2 次确定性 build，不能只报道为“2 native”。Core admission 是 checker 请求，不等同于另一次 Core workload 执行。
4. **UNKNOWN 与失败不扩大权限。** emit/encoding/evaluate 前实际数量先变 null，API attempts 独立累积；未拿到完整结果不能冒称零或已完成。任意异常路径不自动 invoke inverse、close、release 或重试。owned durable intent/response/SQL、原 lease generation 与五 buffer provenance 保留；只有两次明确返回且全部原字恢复后才走成功 cleanup。外围只关数据库，不用 finally 释放未知 owned lease。原首次 adopt 失败由固定终态/结果证明 0 invoke、0 lease，不能泛化为任意 UNKNOWN 可开新 context。
5. **预算与封存没有扩大。** 父 CPU45/65、AS1GiB、alarm60；H75s/1CPU/512MiB/nice19；新 context 仍 total60s、native10s、256MiB、10M Core step。每文件8MiB、全输出含 RESULT32MiB，再由外部 final gate 在可信原 producer 完成后核闭目录及 source/input pins。Context 的 native10s 是官方共享预算链中的上限，不应对外解释为每次都获得新的独立10s额度。

## 必须保留的范围

- 新 evaluation 只对已资格 extent 拒绝例做 context-bound admission；它不重新证明全部30例、不证明编译器语义等价、模型质量或收益。
- 真实 forward/inverse 仍只针对隔离返回字节谱系；不是同一 live allocation 的原地交易模型切换。新的 context/adopt/lease 是研究 service 命名空间，生产 adoption=false。
- Trusted terminal 的真实性仍由根代理/connector 外部证据边界核验；解析保存 JSON 不独立认证远端执行。
- 任一 stage 或实际入口失败保留首败；本静审不授权改预算、重抽、重试或复用其他候选。

本复核新增工作为源码阅读、JSON/文件身份和差分对账；0 目标源码 import/exec、0 数值资格/测试、0 HIA/Core/native/oracle/model/PMF/TEST。后续动态结果不能由本静审代替。
