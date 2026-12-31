# 原始参数提案的只读历史回执

本切片让已有 Agentd shared-terminal 队列能够通过同一个 live learning writer guard 查询原始参数 proposal。固定源码基线为 `8bf1d53bdd155854133e27a27fab1b52ae7d106e`。它不改变原提案、角色/签名、采用或模型消费门。

查询同时绑定 registry scope、writer fence、proposal ID、预期 canonical proposal digest 与原始 predecessor。独立 anchor store 的 scope/fence 必须一致；owner 在同一同步借用内完整重读有界物理日志，包括找到目标后的尾部，核对 frame 顺序、链、内存记录、原 append receipt 和当前独立 anchor。损坏完整帧、不完整尾部、重复、不同 scope/fence 或期望摘要不符都拒绝，不执行修复或 append。

返回值是原 proposal、原 append receipt 与本次核对的当前 anchor。历史成功不会变成当前权限。本日志不保存完整原请求或 attestation nonce，因此不声称还原这些信息；调用方需保留原 proposal digest 和 predecessor。扫描同步持有原 guard，继承 512 MiB 文件上限，尚未进行高并发或最坏吞吐资格。

## 实际验证

- 原 registry 组：11 passed、77 未选择；其中 2 个新增历史控制。该运行在 candidate003 上完成，candidate004 仅修正另一个 Agentd 测试 fixture 的合法签名 payload 解包，registry 受测代码未变。
- candidate004 owner 组：58 passed、329 未选择，含 2 个新增实际 shared-owner 历史用例。测试体 11.621s，P4 冷依赖构建加测试 1077.6071s；源前后相同。4 GiB memory.max 下峰值达到 4 GiB、max 事件 9289、OOM/kill 0；保留真实内存压力。
- scoped `just fix` exit 0，481.088s；14 个候选文件字节未改。两份无关自动修改留证后恢复原字节。随后 `just fmt` exit 0，1.002s，仅 5 个候选文件排版调整。遵循 AGENTS，不在 fix/fmt 后重测。

原 candidate003 的 E0308/0 owner tests、资源门阻断，以及首个 P4 admission 后 nextest PATH 缺失的 0 编译/0测试前缀均保留，没有把外层 exit 0 写成测试成功。完整当前回执和源身份见 `QUALIFICATION.json` 与 `FINAL_SOURCE_MANIFEST.json`。

本次 live 历史 fixture 以真实签名的旧 `NoAdmissibleUpdate` 提案为种子，再推进 live Decision 后查询旧 frame。**native_successful_parameter_proposal_exercised=false；model_adoption=false。** 58 项通过关闭的是限定历史读取接口，不是新的成功参数提交或 changed-model adoption。
