# V5 一字生命周期：真实 Core admission 报告在控制端被拒绝

本次唯一生命周期在 34.809910867363214 秒后以外层控制器 exit 2 结束，原 RESULT 的 `FAILED_OR_UNKNOWN` 保持。底层原 HIA worker 以 exit 0 输出完整 4,481 字节报告，其 Core admission 检查为 `proved`；控制端按现代证明来源合同返回 `HIA_REPORT_INVALID`。这不是参数修改成功，也不是模型质量实验。

## 实际操作范围

已发出 1 次 `hia_verify`，未进入 `hia_emit`、`hia_evaluate`、`hia_evaluate_owned`、native patch 或 restore；模型 forward 与梯度步骤均为 0。此前 Core 身份修正已在该次调用中通过：执行 Core 是 2,338 字节的 canonical 对象，SHA256 为 `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`。历史带 LF 的 2,339 字节导出对象仍是独立身份，未被接受为执行来源。

## 已定位原因与安全意义

原生产端 `hia_proof_contract.py` 为 25,467 字节，SHA256 `f3f52f2b1e1195c26b442f33f17562cca1c2d49ed78ef981e78050fe336bc9ce`。该版本 checker 的闭合字段为 name、method、installation、python、auxiliary_checker_sha256 和 solver，从不发出 `native_selection_sha256`。原 worker 仅支持旧安装的 worker/backend/catalog 源摘要；它在运行前后重算整个已安装 Python 源目录的安装身份。

控制端固定源 `hia_provider.rs` 则计算 `hepta.hia.agent.proof-native-selection.v1` 的 canonical 摘要，包括 `native_helpers_sha256` 明确为 null 的情形，然后要求 checker 给出相同摘要。缺失字段不能证明现代的明确未选择状态，因此这次拒绝保留了该校验的安全意义。后继方案必须是显式版本化、来源和完整 admitted profile 绑定的旧协议适配，或生产端正式升级；不能删掉校验、填入默认摘要或复用失败生命周期身份。

## 证据与局限

本包保留原 RESULT、原完整 worker stdout 报告与控制终态公开投影。原完整 MCP stdout 794,038 字节仍在其原远端工件中；本地仅保留同版本最后 8,192 字节用于准确定位拒绝响应，不把该片段说成完整 trace。整件身份在控制投影中。底层 worker 的读回由原 desktop 控制器保存的记录定位；当前 main 的跨控制器 process-status 查询拒绝该 job，该拒绝原件亦保留，未冒称 current main 已认证该 owner。

Core admission 只证明已识别的全程序检查器接受该 canonical Core；它不建立 lowering refinement、原生执行安全、NDU 价值控制或模型收益。此次没有生成候选参数工件或逆工件，不能宣称一字回滚、3072 全事务或生产采用完成。旧来源、配置、历史和原失败均保持；本公开记录也不声称 V6 已构建或已执行。
