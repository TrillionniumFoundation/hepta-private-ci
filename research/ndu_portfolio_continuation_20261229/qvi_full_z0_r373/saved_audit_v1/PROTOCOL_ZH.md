# QVI full-Z0：完整保存字节独立审计 V1

## 状态与适用对象

本包是 SOURCE_ONLY；审计器尚未执行。四个 Python 文件只经 AST、源码身份和整数维度检查。所有模型、native、NDU、求根、优化、训练、provider 调用均为零。原 Colab 作业、原源码和已发布结果不修改。

本审计针对原冻结 full-Z0 菜单的 12 groups、36 条完整路径、2112 ticks、268 条 word records 和原生 RESULT 报告的 438 checks。原生程序报告 1,389,776 次 word comparison；其中可由两份实际保存端点独立复核的量是 1,368,552，另 21,224 对应未分别落盘的 24 个瞬时 guard 检查。两者必须分列，不能将 cut0 快照冒充缺少的时间点。

## 入口与实际输入绑定

运行入口为 AUDIT_QVI_SAVED_V1.py，必须使用 -I -S -B。它先逐字核 SOURCE_FREEZE.json 以及其列出的全部五个运行文件，再从已经核验的内存字节编译、加载三个审计 helper；不会导入归档中的科学源码，也不会执行归档中的 ELF。源码文件和全部输入在结束时重新读取，比较完整 hash 和九字段 metadata。

命令模板：

python3 -I -S -B AUDIT_QVI_SAVED_V1.py --inputs ACTUAL_ARTIFACT_DIRECTORY --manifest ACTUAL_MANIFEST.json --manifest-sha256 ROOT_FROZEN_ACTUAL_MANIFEST_SHA256 --source-freeze SOURCE_FREEZE.json --freeze-sha256 7a05c7601fe1746945f63ded93be810eebaaf86cbe81fb4d7df9015538c313e9 --output NEW_PRIVATE_AUDIT_DIRECTORY

ACTUAL_MANIFEST 必须由 Root 从实际正常收集回执逐件固定。不可用未知 SHA、当前文件观察替代已有 transport 的身份，也不可用模板冒充执行输入。本包不生成未来的 actual SHA。

manifest 恰有四项：
- schema = hepta.qvi.full-z0.saved-audit-manifest.v1
- artifacts：按 BINDINGS.json 的固定顺序，列七个 zipchunk、QVI_Z0_OWNER.json、QVI_Z0.stdout、QVI_Z0.stderr、QVI_Z0_BUILD.json；每行恰为 name/bytes/sha256。
- private_archive：七块依顺序拼回 whole ZIP 的 bytes/sha256。
- external_receipts：至多八个、总计至多 8 MiB 的外部正常原回执，每行也是 name/bytes/sha256；只核身份并保留引用，不把未理解的 provider JSON 字段转换为已释放结论。

输入 basename 必须唯一且无目录、反斜杠和 NUL。输入文件 leaf 使用 NOFOLLOW，同一 fd 首末以及路径末次 stat 比对。祖先目录安全前提是 Root 拥有的静态 staging；不声称具备对恶意并发祖先替换的完整抵抗。

## 归档与前件接合

七块各不超过 4 MiB，whole ZIP 不超过 28 MiB；明确保留空块。核 trusted manifest、原 owner 的 whole pin、逐块 expected/observed/after pin、准确 59 个成员的顺序、所有 CRC、完整原索引以及累计原字节数。仅内存读取，不 extract、不执行。

完整核验：
- 原 29 件 source 与 3 件 helper 的精确身份；完整 original parent、PUBLIC_PACK 与 owner 源 pin。
- 32 源、4 私有成员、私有容器的 before/after identity 和完整字节。
- 四件私有容器的 ELF/model/input/build 原 pin，不将 BUILD_RECEIPT 的 hash 冒充重新编译。
- child pid/pgid/sid、-I/-S/-B、继承 CPU/AS/FSIZE、单 CPU affinity、nice、deadline/argv、双 EOF、exit0/reap。
- 原 RESULT、FINAL、稍后的 native stdout final、原 owner validation。
- 早期 OWNER_BEFORE_ARCHIVE 的 status=FAIL 是当时尚未形成最终成功结论的状态；检查其字段与最终 owner 接合，不能将此早期字段误报成科学失败或成功。
- 原 owner 明示 aggregate_quota_proved=false、process_group_quiescence_proved=false。审计保留这些边界。
- 末尾 owner stdout 是否完整、正常 provider 是否 COLLECTED/released，由 Root 对已固定外部回执另核；不能只凭较早写入的 owner 磁盘 PASS 推断。

## 每个保存 word 的核验

解析所有 268 条 tag/count/body，不允许额外或截断字节。元数据整数精确核验；所有 2,069,072 个持久化 float words 用 exponent bits 检查有限性，不使用浮点计算。严格保留 signed zero bit 差别，不将近似相等当逐字相等。

182 条原保存关系共 1,368,552 次 u64 比较，覆盖全部原完整 Output、400 神经状态、readout features/logits、events/diagnostics、完整 retained traces，以及每个 checkpoint/resume 对。另做：
- 464 条模型与 cache 绑定关系，108,272 次 u64 比较；
- 12 条 whole 初态对 split cut0 的跨路径关系，10,612 次比较，单列为新增保存关系；
- 286 条 retained trace prefix、对应 step state、最终 state/events/diagnostics/trace 到 Output 的关系，1,740,688 次比较。

总计 944 条保存关系、3,228,124 次 u64 比较。没有模型步、readout 浮点运算或 NDU 重算。24 个没有双快照的原瞬时检查仅列原执行证据与精确缺口。五个 invalid begin 的原执行也只根据原源码/原收据记录，审计不重做负例。

逐关系输出比较字数、失败数量、最多前 16 个 mismatch 的原十六进制词；所有原始 words 仍在完整私有归档中，摘要不替代它们。任何结构/身份错误保留首错、已完成关系和未完成状态，不补造缺少快照。

## 有界执行和收口

建议 Root 独立 owner：一进程、单 CPU、CPU 60s、AS 768 MiB、FSIZE 4 MiB、FD64、外层 120s；这些是后续执行计划，未声称已施加。审计本身有 90s 共同单调期限、128 MiB 物理读取帽、8 MiB 总写入帽，其中 1 MiB 终态 reserve。普通写入不得借终态 reserve。单件不超过 4 MiB；FINAL 不超过 64 KiB。预计记录由固定维度决定，不依赖选择更少案例。

输出为独占新目录，保留 SOURCE_FREEZE.original.json、MANIFEST.original.json、RESULT.json、FINAL.json；外层必须保存完整 stdout/stderr、真实 exit/EOF/资源回执。RESULT 是先写快照，FINAL 和最后 stdout 才包含后续写入/close 状态。所有主错、后续错、清理错独立记录；close 不重试同 fd。最终 stdout 失败仍返回非零，缺少失败文件不等于成功。

这些 actual 输出及 mismatch words 均为私有；Root 负责归入 Library。公开 Git 仅放本 SOURCE_ONLY 代码、证明/协议和无私有字节的静态检查。

## 结论范围

若本审计通过，它证明这次保存的机器字、源/输入和控制证据之间的上述一致性。它不构成任意输入/模型的全域定理，不重演 24 个未保存瞬时时间点，不证明连续 first-passage、不证明语义质量、学习优势或全局最优。Full-Z0 仍含完整一次拷贝的可变长输入 cache、最终长度和游标，不声称学得充分的定长压缩 embedding。
