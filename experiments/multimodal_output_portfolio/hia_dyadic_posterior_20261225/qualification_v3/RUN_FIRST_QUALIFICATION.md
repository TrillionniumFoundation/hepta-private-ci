# 单一身份源 v3 的唯一资格执行合同

本文件是执行计划，不是执行结果。先由 root 完整审读、发布并回读核对
`SOURCE_MANIFEST.json`，然后才允许 prepare、MCP source import、证明、emit 与 evaluate。
当前源码只做过文档/JSON/AST 静态检查时，不得写成已经通过数学或原生资格。


## 0. 两次原失败与 v3 的边界

v1 的唯一评价因 context 总墙钟180000ms到期而拒绝；完整原件、已完成证明与
未知费用均保留。v2只把总墙钟改为600000ms并声明新keys，已经完成一次
345组精确oracle和14个host类型检查，却在source阶段调用工具前被executor拒绝：
builder用v2，executor遗留v1常量。v2没有上传source，没有创建context，
没有import/emit/proof/evaluate；只读manifest discovery不属于数值执行。

本v3不改旧版本。总墙钟600000/native30000ms、1candidate、345固定矩阵和全部
数学核保持。唯一版本值来自已发布`PROTOCOL.request_identity.prefix`，
`identity_contract.py`为builder和executor产生期望身份。catalog来自同一
已验证source snapshot内的CONTEXT_PROFILE。实际工具名单仍固定11stage。
executor还显式核source manifest的原SHA与所有成员，不能只信一个可改的本地路径。

全stage使用v3 keys，prepare/calls/references/retained目录均新建。
functions store原件键为prefix/source_manifest/stage/index；旧证据不会因stage同名被覆盖。
本轮实际返回的response_store_key才是读取该响应的键，不能读取以前的stage快捷键。

发布前可以只执行明确不含远端调用的`identity_precheck.py`：真实request builder的
11stage分别检查正确身份、旧v1/v2 key、错误tool/catalog；运行实际executor内同一纯JS
守卫片段，并核namespace隔离和非法身份。其artifact refs明确是永不提交的合成数据，
不冒充真实服务返回，不运行prepare/oracle/native/VM/solver。

完整发布与新授权后才明确做一次fresh prepare。这次再算345/14是新源闭包准入，
记录实际计数和费用，绝不写成复用旧结果或零成本；旧v2 prepare原件保持不变。
后续各claim及lowering原证据仍先核验，补充诊断与完整批量归档放到唯一评价终态后。
未知沿原请求观察；拒绝保留并停止，不自动换参或再建context。

## 1. 发布与资源前置

外部 publication receipt 使用以下字段：`repository`、
40 位完整 `commit`、`source_manifest_sha256`、`publication_verified: true`。
它必须来自实际 Git 回读，不是本源码自造的授权。
仓库为 `TrillionniumFoundation/hepta-private-ci`，目录为
`experiments/multimodal_output_portfolio/hia_dyadic_posterior_20261225/qualification_v3`。

执行前通过正常只读 discovery 确认 catalog 与所有 profile SHA 仍与
[CONTEXT_PROFILE.json](CONTEXT_PROFILE.json) 相同；保留实际响应。
若改变则停止，先审新合同，不静默换新 profile。
确认已有授权服务路由可提交这一单 candidate 合同；profile/target 的上限不是当前可用额度，
context 也不预留资源或授权执行。
实际准入拒绝、未知状态或资源不足必须保留；不能通过另一新 key 绕过去。

预算固定：1 candidate、0 新模型 tokens、256 MiB、native wall 30000 ms、
总 wall 600000 ms。external costs 中尚未知的量保持 null。
`expected_invocations=0` 指没有承诺生产调用；本次资格真实成本另由服务全量记账。

## 2. 第一次准备（发布后才运行）

在新建目录执行：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 prepare_qualification.py \
  --source <published-source-directory> \
  --publication <actual-publication-receipt.json> \
  --manifest-sha256 <published-source-manifest-sha256> \
  --output <new-prepared-directory>
```

该步骤先核完整 source manifest，再保存原源码与发布回执。
它重建独立整数 oracle 并逐字核对已发布的固定 345 项 WORKLOAD.json，
另执行 14 个 host 类型拒绝检查；该准备不执行 HIA。
14 个 host fixture 不是 MCP API 拒绝测试，不调用任何原生函数。
所有原输入先保存后检查，失败前缀保留；没有假称这一步已获 HIA admission。

`PREPARED_MANIFEST.json` 逐文件绑定所有准备原件。
任何准备失败停止本轮，不覆盖目录或自动重试。

## 3. 按依赖顺序提交 MCP

`make_request.py` 只生成请求数据，绝不调用工具。
每个 stage 使用下面的命令生成一个全新请求文件：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 make_request.py \
  --prepared <new-prepared-directory> \
  --references <actual-issued-references.json> \
  --stage <stage-name> --output <new-stage-request.json>
```

初始 references 文件可以是空 JSON object。后续只加入实际返回的完整 reference；
不从 id 推导 URI，不替换 SHA，不用 plan、context 或外部研究 commit 充当 artifact 身份。
生成文件中的 `tool` 和 `arguments` 是实际调用内容；其余字段是本地来源证据。
每次调用前保留完整请求原字节，结束后保留原响应和开始/返回时间。

| stage | 真实工具动作 | 需要加入 references 的返回对象 |
| --- | --- | --- |
| source | hia_artifact 保留原 assembly UTF-8 | source |
| workload | hia_artifact 保留 compact WORKLOAD.json | workload |
| objective | hia_artifact 保留 OBJECTIVE.json | objective |
| cost | hia_artifact 保留 COST_POLICY.json | cost |
| context | 正常 hia_context，baseline_program=null | context（id/sha256）及其 context_manifest artifact |
| candidate | hia_candidate，import hia-asm.v1 | candidate（canonical Core） |
| core_verify | hia_verify，core admission + same-Core equivalence | core_receipt |
| emit | hia_emit，canonical shared output | native_artifact、build_receipt、原 object artifact |
| encoding | hia_verify，exact native_artifact encoding_check | encoding_receipt |
| lowering | hia_verify，exact native_artifact lowering_refinement | lowering_receipt；其 check 的 lowering_evidence 与五 query artifacts |
| evaluate | hia_evaluate，baseline/candidate 指向同一实际 ELF | evaluation、measurements、cost_ledger |

`hia_verify` 的当前工具元数据没有展开交叉类型参数；
本 builder 的 core/native subject 字段取自同 catalog/profile 已接受的真实工具请求，
并与 [machine validation](discovery_exact/machine_validation.txt) 的 Agent consumption 合同一致。
服务仍须在本轮重新准入；过去的 receipt 不用于满足本轮任何 claim。

先检查每个真实结果再进入下一 stage。
Core identity 的 equivalence 只是反身性；encoding_check 是同实现字节再导出。
只有 lowering 的实际独立结果满足对应 refinement 要求。
五 SMT obligations 必须按顺序为 SAT、UNSAT、UNSAT、UNSAT、UNSAT，
所有 queries、solver/checker 身份、假设、未证明项和 deadline 状态保留。
unsupported、unknown、timeout、refuted 或缺失证据均停止，不替换为有限测试通过。

request key 前缀固定为 `ndu-hia-posterior16-29c21622-20261225-v3`，
后接 stage。accepted/unknown 时只跟随原返回 job/operation 或相同请求身份观察；
不把另一个 key 当作恢复。明确 rejected 后也不自行修改参数重发，本轮保留首次失败交审。

## 4. 评价数量和保全

唯一一次 evaluate 按服务合同先 baseline 后 candidate；
两者是同一个不可变 native artifact，source 没有第二优化候选。
固定 345 unique cases、warmup=0、repetitions=1。
预期每角色 345 native 与 345 VM，合计 native 690 次、VM 690 次。
这四组返回都需与直接乘法 oracle 一致；不得只看 summary 的 pass。

不能把 ctypes 调用时间当纯 HIA 算子时间，不能因相同 artifact 的测量噪声声称加速。
服务可能还有编译、proof、VM、子进程、工具、读取和等待成本；
保留原完整 ledger，未知 external cost 不补成 0。
context 与 build 的实际 target/worker 身份独立保存。

所有 artifacts 按真实 id 保存原字节到 retained 目录；
包含 assembly、workload、canonical Core、object、共享 ELF、上下文、
build/verification/evaluation receipts、全部 proof evidence/assumptions/SMT、
完整 measurements、stdout/stderr、完整 ledger 与终止状态。
每份回读逐页保留 cursor 和请求身份，最终全字节 SHA 必须匹配服务 reference。
只通过正常受权 artifact read 取回，不用路径猜测或绕过凭据。

## 5. 只读原件对账

`actual-issued-references.json` 此时除请求 builder 所需引用外，还必须包含：
`context_manifest`、`lowering_evidence`、`evaluation`、`measurements`、`cost_ledger`。
proof receipt 的 evidence/assumptions/query references 指向的全部原件也必须已取回。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 verify_retained_results.py \
  --prepared <new-prepared-directory> \
  --references <actual-issued-references.json> \
  --import-request <original-candidate-request.json> \
  --import-response <original-completed-candidate-response.json> \
  --retained <exact-original-artifact-directory> \
  --output <new-readback-directory>
```

reader 只读已有结果；不加载 ELF、不跑 VM、不调用求解器。
它还逐字保留实际 import 请求/响应，核 source artifact 的 SHA 与冻结 assembly 相同，
并把该原操作返回的 canonical Core 与后续 build/proof/evaluate 连接；不把一个孤立 SHA 当作来源证明。
逐行把当前完整返回保存并 fsync 后才比较，因此第一异常输入及其实际返回也不会消失。
成功时保存所有 345 组 `n,d`、事件质量与 host 有理后验、四组实际返回、
原子进程 stdout 的 SHA 精确恢复件、原 proof 绑定与成本完整性标记。
若任何字段/数量/身份不符，保留 FAILURE.json、已验 prefix、原件索引并停止。
只读校验失败不是重新 evaluate 的理由。

最后将完整原件、准备源码、请求响应、partial/failure、只读结果逐 SHA/CRC 打包并保存 Library。
公开收据只派生必要来源、结果与匿名资源事实；保留改写范围与原 SHA，
不能把脱敏后的日志冒充原字节。原始私有宿主路径、账户和控制标识不进入公开 Git。
根代理接收完整 manifest/Library locator 后发布结果。
不采用 slot，不改服务 profile，不申请生产权限，不追加模型/旧 400 矩阵执行。

## 6. 实际 MCP executor 的绑定

`mcp_execute.mjs` 是可在 `functions.exec` 中执行的完整单阶段模块，
真实调用 `tools[toolName](request.arguments)`，不是 mock，也不是普通 Node CLI。
每个 cell 只做一次提交或一次原 key 观察；没有自动循环或重新评价。
在完整发布和首次执行授权之后，操作者设置 `hia_posterior_execution` store：

- `authorized_first_qualification: true`，以及实际 `published_commit` 和 `source_manifest_sha256`。
- `stage` 为表中固定项，`mode` 为 `submit` 或 `observe`。
- `request_path` 与其真实 `request_sha256`。
- `prepared_directory` 与本次独立 `execution_directory`。

模块先核请求 SHA、完整 prepared manifest 与已发布身份，
再 create-only 保存原请求/INTENT/started 记录并 fsync，随后才真实调用工具。
`observe` 只允许原请求原字节，且发现既有 completed/rejected 原响应时拒绝再次调用。
正常观察不更换 request key；单阶段最多 100 个显式观察记录，不自行轮询。
原响应同时留在 functions store 与私有执行目录；
若响应写盘失败，完整 store 原件仍保留，标作 unknown 并停止。
这个模块不提供 adoption 或 profile 更新入口。

工具的 `completed` 只说明该操作结束，不代表各 claim 为 proved。
每个 stage 后仍须读实际结果，按第 3 节检查原 claim/身份后生成下一请求。
调用时的宿主路径与动态 operation 标识只进入原始私有包，不写回冻结源码。
本轮 source-only 静态检查不得运行此 executor，亦不得用假工具响应替代首次资格。
