# 现有 REA 模型快照接口与 WSP 参数对象的静态映射

状态：只读源码及接口契约审阅；本项未调用 `rea_model_session_open/query/read/list`，未解析新的 checkpoint，未运行模型、原生内核或资格测试。

## 结论

现有原生 REA 模型会话可以充当 WSP 的**模型结构发现、不可变字节读取和来源绑定层**。它不能直接代替 WSP 的参数修改事务、generation、数值资格或质量决策。两层的数据标识、路径准入与编辑权限必须明确衔接，不能把相似的 SHA 字段视为同一个对象合同。

本审阅固定到 hepta-runtime 研究分支提交 `78b53d88975f51a45c88b5212172c01261dec525`。源码中的会话模块仍与已资格研究 binary 的完整 source manifest 相符：
- `src/mcp/rea_model_session.rs`：27,551 B，SHA256 `b1b9d7dd3c64b2bffe2103c9d28c1eaf349a26527b7d457f11fd09fbc348e095`。
- `rea_model_session_index.rs`：9,365 B，SHA256 `78949494daf1b69c972cadc296ff232ca2d085cbb46016482d04e152af32ed9b`。
- `rea_model_session_store.rs`：9,810 B，SHA256 `cca81c873da87e10fe5dcb2125b2e5e545d0444d6346e51e279d3485f41e43b6`。

三件源码已全文读取；主文件首次合并输出发生显示截断，随后完整补读末段。另按需读取 `rea_model.rs` 的目录/编辑描述符路径和 `rea_model_parser.rs` 的格式分派、safetensors 结构验证路径。没有将这些文件中的测试存在误记为本次执行测试。

## 实际接口

| 接口 | 已有合同 | 在 WSP 中的角色 |
|---|---|---|
| open | 输入绝对路径及完整小写 SHA256；由认证上下文提供 owner；捕获完整原文件和 1 MiB 分块承诺，再解析并保留目录 | 固定模型版本和参数字节来源 |
| query | session_id、tensors/metadata/summary、offset、1–256 行；只读取已提交索引页，不重新解析模型 | 得到 dtype、shape、张量名、偏移与 verified storage extent |
| read | session_id、可选精确 tensor_name、offset、1–65536 B；验证触及的完整 1 MiB chunks，返回范围原字及 digest | 读取选定参数 before 字、映射权重坐标 |
| list | 只列相同 owner 与当前 policy 的已提交会话；验证 manifest 身份和文件结构，数据分块在访问时核验 | 重启后发现原会话，不依赖原源文件仍存在 |

单快照上限 32 GiB、保留总量 64 GiB、最多 32 会话；没有自动驱逐。发布在 Linux 上以独占存储锁、owner admission、create-only rename 和父目录 fsync 完成。超时意味着提交状态未确认；源代码要求按相同 path/hash 对账，不能当作已失败后另开新身份。上述合同来自固定源码，不是本次运行观测。

## 可直接使用与仍需桥接的边界

1. **BP4 原格式 F32 safetensors**：位于已准入 controller root 的原模型可由 open 捕获；query/read 可以给现有 F32 WSP patch 提供全模型 SHA、tensor_name、verified extent 和 before 原字。49 个 B 坐标或 147 个 Q 坐标仍需明确映射回 w2/b2 原布局，不能只按扁平向量序号传入。
2. **已经发布在 WSP runtime 私有状态目录的 artifact**：REA 的 `source_allowed` 明确拒绝 runtime state 路径，也拒绝 controller root 本身。这类 artifact 不能把私有路径直接塞入 open。需要已有明确授权的导出工件，或另立内部 owner-bound 连接合同；本审阅不修改准入谓词、不把私有路径改名当作准入。
3. **R3/939b 的 gzip JSON checkpoint**：固定 parser 只分派 GGUF 或 safetensors；没有 gzip JSON 模型分支。现有 snapshot API 不能直接将该原模型变为可查询张量会话。直接强制转 F32 会改变候选；原 gzip、F64 words 与任何派生只读表示必须分别绑定。
4. **F64 原生 typed patch 功能核**：已有独立原语资格不等于现有 TensorPatch owner 支持 F64。固定 `inspect_tensor_descriptor` 的编辑准入仍要求 safetensors 且 dtype 为 F32/F16/BF16。不能用 snapshot 的一般字节读取能力冒称已扩展 owner 编辑宽度。
5. **新 Q147 native dual proposer**：输入是固定线性问题的有序 A/b、v/x、完整 λ 和八项 digest。它不是 checkpoint 格式解析器，也不接受 REA session_id 作为 owner 或 generation。当前需要上层 binding record 把 snapshot/source SHA、原张量坐标、完整问题 SHA、owner/current policy、WSP generation/profile 显式连接，再走既有独立 patch/验证/回滚路径。

## 最小连接记录

建议记录 `session_id + snapshot_sha256 + parser_schema + tensor descriptors + coordinate map`，并另绑定现有 WSP 的 `owner/policy + artifact/cohort + generation + exact problem + numerical profile`。读取参数后验证完整 before 字；规划输出经过原域精确后验检查及独立质量门，才可形成 typed patch。逆变换继续由原事务保存的 before 字、原 artifact 身份和实际 generation 负责。

这是一份接口映射，不是新增 MCP 工具的实现或验收。REA 记录自身显式声明 `rea_evidence_compatible=false`、`model_execution=false`、snapshot 非 live source；目录解析正确既不证明内部电路解释正确，也不证明权重编辑提升 NDU 或模型能力。

## 主来源

- [固定会话实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/78b53d88975f51a45c88b5212172c01261dec525/src/mcp/rea_model_session.rs)
- [索引实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/78b53d88975f51a45c88b5212172c01261dec525/src/mcp/rea_model_session_index.rs)
- [存储与发布实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/78b53d88975f51a45c88b5212172c01261dec525/src/mcp/rea_model_session_store.rs)
- [模型目录和现有可编辑 dtype 入口](https://github.com/TrillionniumFoundation/hepta-runtime/blob/78b53d88975f51a45c88b5212172c01261dec525/src/mcp/rea_model.rs)
- [GGUF/safetensors 格式分派](https://github.com/TrillionniumFoundation/hepta-runtime/blob/78b53d88975f51a45c88b5212172c01261dec525/src/mcp/rea_model_parser.rs)

