# 原生第二批训练、第三代发布与双来源冷恢复

本资格关闭一个具体产品入口缺口：显式选择实际已发布的 gen2，以另一批真实本地 Native App Server 观测训练 gen3，使用独立的新 ModelUpdate，并在原 Artifact owner 中发布；随后全新 CLI 进程从实际 ACK、CURRENT、两个原 Memory owner 和各自的独立持久边界恢复 gen3 的有限父本读取。

资格通过的是同一认证 agent、同一 workspace、两个实际数据库的结构化两动作 CellHead。没有跨两个独立用户，没有把父本读取当模型采用或独立 usefulness，也没有新增 Chain 结算权限。所有 teacher 响应是预先编排的合成 SSE。原始 source、日志、失败轮、测试与 owner payload 均保留。

## 可复核身份

| 项目 | 值 |
|---|---|
| 前置实际代码 checkpoint | `ee0cafa116c22a3f353f83c0bad6c32f22ab612f` |
| Stage4B 独立复核文档专用 commit | `40b85ae868779d35d926dfac29b626ac672c4dcb` |
| 实测 codex-rs tree | `05fb8d01646855b4a751bedff890356fbac1ddc3` |
| 格式化后 codex-rs tree | `c4045304fa2a176625226f296f7a2b0e88e32334` |
| Nextest run | `bbb7b4c3-7a3b-45f9-bc72-212dffc087ef` |
| 定向结果 | 1 / 1 PASS，54.658 s |
| 实际 operator binary SHA256 | `cf187226f2edd977c0edf8fbe6ec3e94670bc6be1696c390a1557de2a94be56b` |
| 实际 Codex driver SHA256 | `9212a7aed168dcf097314f1782c1f6a71605361290c5c1009dd211d2e88a8b91` |

driver 是此前已记录的构建，不能称为本次全部新 source 的 Codex 二进制。当前 checkout 是具有精确 codex-rs 身份的审计投影；没有声明上游全部仓库内容或全部测试通过。`tested-source/` 保存测试时的实际文件；`source-identities.json` 区分实测、格式化和先前 driver。`just fix --locked --offline -p codex-hepta-infer-worker-host` 与 `just fmt` 都返回 0；按仓库规则没有为格式整理重复运行测试。最大生产文件 493 行。

前置新增直接依赖触发的 `just bazel-lock-update` 仍 pending。Bazel 9.0.0 已实际下载，先前超时残留 server 的旧下载线程阻塞在 gRPC 输出；只对本任务确认过 workspace 的 server 执行标准 shutdown 后，重新运行原命令。未手写 MODULE lock、未跳过校验、未将 Cargo PASS 等同 Bazel gate PASS。

## 新入口与权限边界

- `--continue-current-cell` 接收精确新配置 SHA 与原父本选择。选择包含原 config、payload、publication descriptor、artifact / cell / generation、registry CURRENT pin。请求不能填写 producer。
- `SelectedOperatorParentV1` 从原私有目录与独立 floors 重新打开原 Memory / Artifact owner、原 strict journal 和实际 ACK。producer 必须同时等于原 Artifact authority 与 strict journal owner；新 run 保留 control / agent / workspace / cell / action profile，拥有独立目录。
- 读取父本快照只产生描述。新 Native 观测完成后，新的真实 Memory 来源与新 Replay purpose 生成实际 training preview；原 authority registry 之外的本批新 registry 对该 preview 单独发出 ModelUpdate。
- 实际 fit 持有两套原 Memory 的 current / writer 边界。旧父本经过 `with_current_parent`，必须逐字节等于本批输入 parent 且 action binding 一致；新 ModelUpdate 仅围住本批 journal admission 与 numerical fit。
- `--publish-continued-artifact` 在两个来源都当前有效的边界内再次验证父本，并把 strict gen3 completion 发布到原 Artifact owner。签的是新的 gen3 publication request；不重签旧 request、不续发旧 writer lease、不修改旧 journal 或 grant。
- 新 publication 的真实 ACK 之后，通过独立 CAS floor 保留其 signed CURRENT。这里的 registry append 是登记边界更新；不会自动选举全局模型，也不撤销旧候选。
- `--read-continued-parent` 从独立进程读取原 gen2 与 gen3 的实际 ACK，持有两个原 Memory 的当前来源边界，并核对调用者明确提供的新 CURRENT pin。它不训练、不重发 publication、不采用模型，也不读取私钥。
- 新模型的使用被限制在同步借用的父本检查回调；输出是模型身份描述，不是可转移许可，更不是 Evaluation 或 FinalUse。

相同的模型 producer 与全新的训练 attempt 是两个字段。若简单按新 run 派生另一个 producer，原 writer lease 不覆盖它；本实现通过真实原 authority 与 journal 恢复 producer，未开放任意 caller 字符串。

## 三轮完整账本

| 轮次 | 合成原生观测 | 实际 fit | 实际 publication | 结果 |
|---|---:|---:|---:|---|
| 01 | 12 | 2 | 2 | gen3 候选已经形成；发布 preview 正确拒绝错误的 8 MiB Replay budget |
| 02 | 12 | 2 | 3 | gen3 发布、warm 与 3 次 cold 成功；缺 ACK 的具体诊断断言写错 |
| 03 | 12 | 2 | 3 | 全部定向回归 PASS |
| 合计 | **36** | **6** | **8** | 只第 03 轮是完整通过资格 |

Replay budget 参与原 source frontier 的摘要。将两个 owner 的预算相加会改变历史承诺；第 01 轮实际 `SourceUseDenied` 后，只把预算恢复为原 4 MiB，没有放宽验证器。

第 02 轮移走 gen3 ACK 后，旧 gen2 父本读取先检查同一 owner 的新 CURRENT，实际错误为绑定原 gen3 operation 的 `Artifact owner: RecoveryRequired(...)`。它比随后选中 gen3 ACK 的检查更早。第 03 轮只修正这一精确拒绝断言，产品检查不变。`attempt-01/`、`attempt-02/` 保留完整失败日志、身份与从实测通过源码还原该轮的 patch。

## 实际正负控制

成功轮完成两批各 6 次本地原生观测、2 次正式 fit、genesis / gen2 / gen3 共 3 次 publication。gen3 warm 恢复以及 4 次独立 CLI cold 恢复都成功，其中一次暂时移走原 writer 私钥；没有私钥也能只读恢复，且没有创建替代 key。

以下各项在实际路径拒绝：caller 自行填写 producer；旧 CURRENT pin 冒充新边界；缺失旧 Memory floor；缺失新 Memory floor；缺失 Artifact floor；缺失 gen3 ACK。被暂时移走的文件均未由 cold 路径重建，恢复原文件后再次冷读成功。

随后由实际同用户 Artifact owner 撤回原 genesis dataset，gen3 冷读明确返回 `Artifact manifest: WithdrawnDataset`。这一控制发生在任一 source grant revoke 之前，属于 clean-lineage 祖先撤回控制。

再随后，分别通过实际 Memory owner 撤销新来源与旧来源；后续进程都观察到 `cognitive scope denied: shared use unavailable`。这两次按顺序发生在祖先已经撤回之后，**不是两个独立 clean-lineage source-revocation 实验**。机器可读 `verification.json` 对两个 isolated 标记都设置为 false；不把顺序拒绝扩大为独立实验结论。

原两批 journal、witness、authority grant registry 和两个历史 signed publication descriptor 全部逐字节保持不变。最后 fixture 的祖先已撤回、两来源已 revoke；归档是历史证据，不能恢复为新的当前使用许可。

## 模型、保留检查和时间口径

gen3 payload SHA256：`8b4ae8987b2a417f069656cb53db11c92d6e3c9715931bbebc4a9abd8c39fd34`。实际 owner payload 与 candidate 文件逐字节相同，分别保存在 `artifacts/actual-owner-gen3.json` 与 `artifacts/candidate-gen3.json`。cell 为 `cell-continued-first`，action binding 为 `1bcd4b4bae4f70b09f52ed472189665a8119b75e53785f99312d4b8b00e39aaa`。

新批次 5 个训练输入预先固定为 `[-6,-2,2,6,-4]`；原 retention 输入 `5` 保留为本批唯一 retention 行。旧批训练为 `[-7,-3,3,7,-5]`。实际规则仍要求 retention error 增量不大于零，辅助 value / uncertainty heads 不变。这里仅覆盖一个冻结 retention 输入，不能推成旧模型全部能力保留或真实分布泛化。

成功轮的 native numerical receipt 记录 fit **544,333 ns**；包含该 fit 的 parent wrapper **532,067,666 ns**；publication pair 总计 **1,544,036,583 ns**。四次 cold CLI 内部总时长为 3.332 / 3.462 / 3.999 / 4.236 s，均排除最终 result 文件写入。这些范围是嵌套测量，不能相加；fit pair 总计未单独插桩，也不能把差值归因给某一种签名验证。`timings.json` 保存原整数及口径。

## 尚未关闭的目标

本轮不提供长期 ParentUse 续权。原 Replay 300 秒、原 owner lease / clock 合同以及 Artifact 自身的 expires_at 都保持原样。下一合同必须明确区分历史训练事实、当前 derived-model 使用权和新的 ModelUpdate，并由实际 source / Artifact owner 对新用途授权；不能延长 TTL、重解释旧 Replay 或绕过祖先撤回。

尚未证明跨独立用户 A→B 的冻结任务增益、B 实际采用同一 candidate、全旧能力保留、独立 evaluator、反作弊 PoUW、Chain 结算、自发 Neural Circuit / 组织形成或新的 foundation model。当前接口也不能直接当作任意深度多代链的自动遍历器。

`evidence-manifest.json` 列出原始文件路径、SHA256 与字节数；`run/`、`boundaries/`、`original/`、`artifacts/`、`tested-source/`、两个失败目录以及 `style/` 共同构成完整可审证据。
