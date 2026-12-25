# 已存 robust word 到端点来源准入：限定独立审阅

## 结论

限定已读源码未发现确定阻断。候选根为 `/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_admission_review_v1`。全部 9 件 53,754 B 已完整初读与末读，内容、长度、SHA256 相同。SOURCE_MANIFEST.json 为 1,140 B / `60a6c4005d5cdfe96f2b936577fc02fe4f47adf7adb71b3d45253bd15058a6ce`。

本轮没有执行或导入候选、AST、来源准入、F64 形成/验证、LP、NPZ、模型、AD、exp/log、H 作业或 Git。Root 已报告的实际 word H0 与本轮静态审阅分开；本审阅不查询该 H，也不把其参考合格改称实际 q+ 端点通过。最终装配仍在本包之外。

## 1. 原件与实际 H 边界

源码要求固定 typed H 投影的 job、64 字符小写十六进制 digest、严格整数 exit 0，以及 complete/durable/terminal/双 EOF 都为 true。固定投影绑定 Root 实际 word H `1a2a91aa0ef-d253-1ea90`，digest `f1a09c3d94b9f0f18d45d6113dd2039937e481bca8d9d16e87153d2c683b7af3`；这些字段不是从本地 passed 自动推导。

本轮完整读取实际 word MANIFEST.json：7,124 B / `dec1cace4d65e0eb396a04580719154d207fa32d8aa7e13a30f00735f9970ac3`。其 62 个成员及清单自身与 ROBUST_WORD_INPUTS.json 的全部 63 个 word pin 相等。加三份原始双 bias 字值、三份 E96 role 绑定和一份原 E96 manifest，计划恰 70 个唯一绝对路径。

完整 RESULT 的已固定身份是 934,735 B / `aaf45e84c00e8287333b959f067754fff0688ca18357af2474a089db15e6714d`。本轮未再读取这个大 RESULT 或全部 form 的正文；Root 与作者已读的实际结果范围不冒充本审阅的读取。真实准入必须按本源码完整读 70 件两遍，不能只用上述 pin 比较代替。

## 2. 54 个原 API 与完整保存字段

已与先前完整独审的 word_saved_calls、word_matrix_study 对照：六次 matrix_prepare、24 次 word_form、24 次 word_check，标签与角色逐项唯一匹配，attempted/returned/saved 必须为 true，失败字段不能存在。

每个 API 的 output_identity 必须匹配完整文件 pin；文件内的完整 observation 必须等于实际 RESULT 保存的同名 observation。两个矩阵准备角色、六个 full_matrix_prepared 状态和 root denominator profile 单独核对。

每个 k 的 form 与 check 通过 source_form 的完整文件身份相连，独立 check 的 seed/k、reference_status、qualified、complete 和全 2048 行检查声明均核；study 内槽位也必须指向相同 form/check。24 个 slot 的实际 96 偏移、96 个字值、1536 hard bounds、512 root bounds 全部保留，不只消费压缩成功标志。

这条证据的依据是实际固定程序/H 与完整原件，不是在新 admission 重做 2048 行数学。qualifier 可以保存 rejected 或 bounds_unresolved，缺来源/技术未完直接 incomplete，不能伪造成参考拒绝。当前实际 24 qualified 也未被写成任意未来输入默认。

## 3. STEP600、角色与输入次序

三个 original_words 必须匹配旧 word 输入计划 pin，E96_RESERVATION 必须匹配固定 E96 manifest；两者的 seed、同一 STEP600 pin、两个 bias role 与完整 21 role 身份相等。新 model_bindings 保留两个原字值列表及 checkpoint pin。

全部 24 槽的原 64+32 字值与对应 original_words 相等，512 IDs 必须共同、唯一且完整。已审 prototype 在模型加载前继续比较真实训练 IDs，之后实际核 STEP600、完整 21 roles 与两块原字；已审 decision 和父 rows 保留同一 ID 次序。因此本模块不会以来源 JSON 的声明替代实际模型/数据加载门。

原半径 1/16、八步 k=0..7、∞盒、epsilon=1/512、eta=5、k-major/seed 升序保持。candidate_packet 与已审子端/父端 candidate_plan 的 schema、字段和来源结构对应，没有旧 mixed64+sparse32 的 rho 字段残留。

本模块仅结构和身份检查，不调用旧 4096-bit Fraction parser。保存实际 p 与 p/4 仍由先前独审的 child/parent core 以 32768-bit 上限独立解析、比较和计费；原五门不变。

## 4. IO 上限与首末身份

复用原 e96_qual_owner_io.Book 的完整固定字节：canonical path、非符号链接末文件、regular/nlink=1、固定长度/SHA、fd 首末 dev/inode/size/mode/nlink/mtime/ctime 稳定以及 close 结果。实际返回字节先计入账本，读取请求受剩余额度限制，未改原行为。

正常路径为两遍 70 数据文件，加两份计划的首末读取，共 144 次。固定一遍数据 14,510,200 B，两计划为 15,595 B 与 9,654 B；总 29,070,898 B，小于原 33,554,432 B 读帽。调用帽 256 不变。每遍最大 15 MiB 加计划的保守双遍界 31,738,732 B 也在原帽内。

本轮从实际 manifest 核到最大文件为 RESULT 934,735 B；最大 form 551,930 B，原上游每 API 1 MiB 写帽仍满足。新 reader 的单 body 上限是 8 MiB。两 gzip 只核完整压缩原字节，不解压，也不冒称重演 reservation/event。

首错由 primary 锁存；finally 对已经完整入账的来源重新核 pin，再核两个计划。读取、截止或 close 的后续错误单列 cleanup，实际 Book 事件保留，不能覆盖原首错或继续返回 tables。只有所有 144 次完成且关闭、首末身份相等才有成功路径。

成功返回前还实际编码完整 candidate_packet 并检查原 16 MiB 单 JSON 帽；失败保持 unresolved_incomplete，不裁剪逐行 bounds。child 与 parent 各自完整读取、各自保存费用，compare 只去除经严格非负整数核验的时间字段，其余内容须严格同类型同值。

## 5. 不变来源与剩余装配

WORD_STAGE_INPUTS.json 为 9,654 B / `6f55711e59bd77baedd0fd06527a63d4199720a2a8ebb00d198971fc759da553`，与已独审 word 输入计划完全相同。它的 16 原 pin 与实际 word RESULT 的 input.before/after 比较；numeric lineage、实际授权副本、source/runtime 首末等门也保留。

当前两组实际源码行数为 415 与 238，分别不超过声明 430 与 238，均小于 500。计划只物化本模块及两份来源计划，不把原 70 数据复制进源码树；最终 source inventory、owner 入口、runtime/恢复 profile、正常 Git 发布回执与实际子父执行仍须在最终装配独立核验。旧 104 个 mixed 输入不应被原样混入新闭包。

## 关键身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| e96_endpoint_inputs.py | 18869 | a6e1ad18b1d85a52c5c494a58bc721bee88a462ec65fbbc56dee7479bef88fc5 |
| ROBUST_WORD_INPUTS.json | 15595 | 0bd4c33437586781d25c2729b67af80d22ca1b0dcbddc24567dff35fad3986ad |
| 原 e96_qual_owner_io.py | 5778 | 656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3 |
| 原 margin_certificate.py | 8379 | bac271eda7ab8ad50edd7eae02b5eaf03db0eb9f060d8737147914a0c4a5ae30 |

完整 9 件、依赖与实际清单身份见 READ_IDENTITIES.json。本结论只覆盖静态来源准入与已审接口的对应，不宣布端点收益、实际鲁棒改善或全模态目标已完成。
