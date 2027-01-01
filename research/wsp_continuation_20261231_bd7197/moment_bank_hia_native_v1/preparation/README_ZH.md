# 固定矩库 HIA 原生验证准备

本目录为新的独立固定域：原始F32字节 → 精确dyadic整数点积 → F64位模式 → 扩域整数NDU证书。科学执行尚未派发。

主源码是source/generate_core.py与其真实生成的moment_bank_q29.core.json；source/run_native_once.py只在新source review和root单次admission后运行。build_prepare_r5含真实Core校验/emit/link结果和完整外部exit0；它没有加载或调用目标库。r1到r4准备历史保留。

PROOF_ZH.md覆盖J=mQ与M=−J符号、0x80000000、i64乘加、尺度、溢出、整数根区间、严格全库选择和F64 readout语义。PROTOCOL_ZH.md固定数据、资源、计账与失败规则。任何完整V8、旧Q16、旧native影子或installed UNKNOWN成功标志均不复用为本次成功。

source/prepare_freeze.py仅做AST/确定性Core生成/原文件身份检查，不调用head或native。其实际freeze通过后，独审应写schema hepta.moment-bank-q29.independent-source-review.v1，含review_pass与source_freeze_sha256。root再创建一个新execution-admission，不能把ADMISSION_TEMPLATE.json改成true。

计划只有4次同步moment_bank_q29入口，每次消费完整1446树；已知winner只在宿主末端比对历史资格，绝不进入内核或选择输入。对比全部原保存的11568行readout位和5784目标证书。不再生成环境law、运行原head、训练或采样。

调用者使用外部35s deadline和2s kill grace；worker另有CPU25s、AS256MiB、body壁钟30s。必须收真实外部终态。actual_once已经存在或上次终态未知时，不得重放。

这是现有Git研究工程内的准备包，root统一提交/Library归档。此目录和未挂Git tree不是生产部署。
