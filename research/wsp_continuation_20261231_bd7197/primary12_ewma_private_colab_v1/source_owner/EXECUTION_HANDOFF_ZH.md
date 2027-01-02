# EWMA-only：Root 唯一实际交接

1. 原 request `wsp-bd719729-primary12-private-colab-v1` 终态保留失败；不重派、不改旧输出、不把新结果并回旧成功。原 complete failure custody 已由 Root 创建，真实 SHA 见 FAILURE_HISTORY.json。本包对旧结果仅引用 Root 的实际读回报告，没有再次解析旧数值。
2. 新 request 为 `wsp-bd719729-primary12-ewma-private-colab-v1`，根为 `/home/qian-qi/HeptaRuntimeTasks/wsp-primary12-ewma-private-colab-bd719729-v1`。如果该新身份出现 UNKNOWN，只观察该原身份，不自动重试/换账号。
3. 原始数据 ZIP 已在 `/home/qian-qi/HeptaRuntimeTasks/wsp-primary12-original-stage-a-bd719729-v1.private.zip`。metadata 只读取该固定原路径并校验 748086 B / 6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e，不覆写或再上传它。缺失/字节变化即失败。
4. 独立 reviewer 完整读取新 entry、materializer、协议及机械差异后，将真实 review 原字替换 false 模板。Root 再生成真实 admission：只把 exact_proposal_execution_admitted 置 true；fixed_checker_execution_admitted、hcsn_execution_admitted 和所有其他执行许可必须为 false。maximum_proposal_calls=2，maximum_iterations_each=64，fixed_checker_cases=0；原 ordinal 为 [3,4]。Root admission 同时绑定真实 review/source_freeze/entry/protocol SHA。
5. 组装 15 source/control 文本的完整 stdin（包内 template 尚不能通过）。metadata 请求中的 args[3] 必须等于已冻结 source/materialize_once.py 原字；stdin ≤1MiB。Root 保存真实 packet/request SHA 后一次派发。H 外 30 秒，内 25 秒/CPU10,12/AS256MiB；只做 AST+compile-only 和 source/input byte custody，无数学函数执行。
6. metadata exit0 后，核新 15 input manifest/source、原 ZIP 前后、实际 route pins 与回读结果。Root 初次选择当前有资格的 account，替换 PLAN 的唯一 account 占位符；同一 request 正常 plan→核精确 source/manifest/profile/account→execute→inspect→collect。60 秒/private60/4MiB 合同保持，无自动 account 轮换或所有权绕过。
7. raw JSONL、summary、ZIP 均为独立 artifacts；即使 ZIP 缺失也须收集持久日志前缀和 stdout/stderr，保留外层/provider 真实终态及 before/after attestation。只有真实 receipt/effect/phase 证明 owned release，不依赖不存在的 outcome.resource_released 字段。外部失败优先于内部 RESULT。
8. 本次成功最多覆盖 EWMA 两个连续提案；HCSN/20 checker 的历史成果只来自原记录。新 task 对 EWMA 输入、域构造、独立构造和 constant-axis 检查均单独计账，不能称总工作只有两次函数。2.5MiB 日志和4MiB组合门可能再拒绝，拒绝也不得调整预算或删证据。

原九定义模块在 private_source/ 复用；history/ 保存旧 entry、materializer、protocol 和两冻结原件。机械替换清单可以从旧文本逐项重放得到新控制文本；此验证只是源字符串比较，不声称本地 Python AST 或数学运行已经发生。独立实际 metadata 与科学终态仍待 Root。
