# Q2 完整原件正常只读接收

接收已完成：固定原 XZ 的全部 163 块、单流解压所得 ZIP 及全部 148 个业务原件均通过完整原字核验。
全程只使用正常只读文件传输与本地纯数据解析；没有重新运行 Q2、模型、codec、interval、CI 或 H 进程。

## 完整原件

- XZ：10,622,648 B；SHA256 ca0dfe55ee35bcc0c4be4c3c8b9df870830f5e991536ddb40710aba8164a6bb9。
- 完整 XZ 正常 Git create_blob 返回 012b45049522d74c1a9d2f6811ce79cd4cb35eb4，与独立原字 Git SHA1 相同；base64 请求 14,163,532 字符。没有尝试不支持的 binary fetch_blob，full_binary_Git_readback=false。
- ZIP：48,398,874 B；SHA256 34e96fcb0445c70d284e29ba278bfe6090912b22181d86a42def242d4e5ccd18。其 67ead35692541ff95ef203a215aa53ca74019509 仅为本地计算的 Git 身份，未称已上传这个原 ZIP。
- 148 原路径合 48,375,228 B；精确 namespace、重复／异常路径／链接／加密拒绝、全部 CRC、两个 manifest 全成员长度和 SHA 均核同。
- outer 147＋自身＝148；child 142＋自身＝143，另 5 份 parent/lifecycle。16 个 bundle 的 1,216 段均按连续 offset／length 逐段 SHA 检查，无缺段或尾随。
- XZ 使用 64 MiB LZMA memory limit、严格单流、拒绝尾随数据；输出长度与完整 SHA 固定，未重压缩。

## 正常传输与原错误

- 固定 host desktop、同一路径、version 2050:56918858:10622648:1797701568228888618:1797701568228888618；每块≤65,535 B，offset／size／next／eof／chunk SHA 与实际返回绑定。
- 15 个原生 SSH255／Connection closed 读取错误完整保留于 transfer index 和单独错误索引；仅重试读取，没有新归档或科学作业。
- 所有成功块的原始 native response、base64 和批次元数据仍在本地 q2_xz_chunks；Git 此包保存每块身份索引及全部错误原文，不冒称 163 个含完整 base64 的成功 native response 另已逐个上传。
- 本地一次结构探针误把 structuredContent:null 当作可迭代对象，保留 TypeError 原因；随后解析正常工具 text JSON。原块未变、未因此重读远端。

## 科学结论边界

- 保存字段显示 parent passed／child started／worker completed／phase complete；decision committed=false，CE、content B、seed invariants 的接受条件未全部通过，保留 accepted checkpoint ef11…。
- 这些是原报告字段与原字完整性结论，不是新的 exp/log 区间重算、codec 重评分、F32 模型复现或部署授权。
- 首个 ASSEMBLY_AND_ZIP_CRC 报告原样保留 manifest_crosscheck_complete=false 的中间阶段；后续 RAW_ORIGINALS_MANIFEST_VERIFICATION 明确所有 manifest 与 bundle 检查已完成。

## 本地完整路径

- /tmp/hepta_ndu_20261217/q2_fixed_feedback_head_originals_148.received.zip.xz
- /tmp/hepta_ndu_20261217/q2_fixed_feedback_head_originals_148.received.zip
- /tmp/hepta_ndu_20261217/q2_fixed_feedback_head_originals_148/

此交付同时保留实际读取／纯数据检查源码、原始输出报告、两 manifest、parent/phase/stdout/stderr 与主要科学 JSON。完整其余原件由原字 XZ 自包含保存。
