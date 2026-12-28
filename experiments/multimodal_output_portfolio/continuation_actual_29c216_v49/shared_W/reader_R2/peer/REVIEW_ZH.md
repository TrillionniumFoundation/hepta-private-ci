# 三臂 TRIAL reader 与 literal mapper R2 独立增量审阅

## 结论与范围

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 两份冻结 R2 的实际差分在所审范围没有必须修改的阻断，可由 root 依据真实输入与执行授权运行。此结论不是 reader 实际成功，不撤销旧失败，不认证所有未重算的生产算术或实数生成器。

源身份分别为 7814e2c5df3098640f800a9348801d100315fff84a9b1fb440bddd355b6d0c57 与 12282343b27b5ea82a622f341b949f09470aaca1062de6ae707476be33c4ef01。前者 85 payload / 86 ZIP 成员 / 22 AST；后者 113 / 114 / 31。全部成员逐字比对清单、ZIP CRC/EOF 和本地原件。两个旧包全部逐字核对：reader 71 原件不变、2 改动、12 新增；mapper 92 不变、5 改动、16 新增，均无删除。mapper 内完整 reader 86 件与 R2 同字。

## 确定失败与单行修复

已全文读实际 J-priority TARGET_REQUEST_NODES 三节点原件、capture 描述、原 RESULT 的完整 target_cache，以及生产 gh_targets.py。保存节点 2 明确为 tuple，属于 observation_identities；public RESULT 是 JSON array。生产者先以 returned=False 保存请求，随后仅将 attempts 中 returned 改为 True。独立标准库元数据核对表明：旧直接相等为 False，将 returned=True 后所有字段经 JSON 边界逐值一致。没有构造新正常回执或调用 decoder/reader。

trial_generation.py 只有最终 one-release accounting 的一处 == 改为既有 same()。已全文读 same：仅把 list/tuple 投影识别为同序列；其它标量类型必须相同，float 逐 binary64 字节，WordArray/WordScalar 逐原始词。字典字段集合、嵌套全部字段仍核同。完整 typed 图、别名、单次释放、returns=1、三旧 export、零新目标源读取、完整 72 payload、18 hard returns、39 native callback、费用及三臂各自接受规则没有改变。这是已经定义的公共 JSON 边界处理，不能据此合并任意跨图对象身份。

## 安装器与失败保全

两份安装器全文已读。新 root create-only 后同步 root 及其父目录；逐路径组件检查，只有新目录才同步该目录和直接父目录。每个新文件仍 O_EXCL/O_NOFOLLOW 创建、完整写、fd fsync、直接父目录 fsync、全部字节读回。已有祖先没有新增直接目录项，因此无需对每个深层文件再次同步整个祖先链。末尾 source_package/root 同步保持。

120 秒绝对不可捕获退出、CPU 40/50 秒、AS 256 MiB、stdin/ZIP/成员上限、完整清单/CRC/EOF/AST 门均保持。异常路径构造 passed=False；最终成功仍要求 passed 且 error is None。到硬截止只能保证已完成 durable prefix，不保证完整失败封档或一定在预算内完成。未运行安装器或计时夹具。

## Mapper 与实际入口

mapper 的 ENTRY.py、trial_literal.py、literal_words.py、原始数据、基线、计费、精确字实数定义均原字。仅 extract_contract 的 profile/key/remote 和 reader MF 变更，完整新 reader 继承已核。新源不改变 J-priority 的四质量约束，也不把 NDU-only 导入其约束。

已读两安装请求与三 reader / 一 mapper 正式请求，核 installer 脚本文本、base64 中完整 ZIP、source SHA、输入 SHA、新独立 root/output/key。四个 reader 外层保留 CPU affinity，实际三臂原输入原字；mapper 仍同 J-priority 输入。旧 controls/MAKE_INPUT.py 与旧文稿作为继承原件保持，执行以 R2 delivery 的显式已填请求为准。

## 检查纪律与证据

仅本地文件/JSON/ZIP/AST/compile 元数据操作；零候选导入、零 reader、零数学/模型/目标/native、零 H、零 Git ref。初次控制元数据检查误将每个 -c 参数都当 installer，在 affinity wrapper 处断言中止；已保留说明并仅对 NORMAL_INSTALL_REQUEST 进行正确比较，没有执行任何参数文本。全差分、清单原件、控制 pin 核对与实际边界记录随本报告保存。运行后的所有终态由 root 独立取回。
