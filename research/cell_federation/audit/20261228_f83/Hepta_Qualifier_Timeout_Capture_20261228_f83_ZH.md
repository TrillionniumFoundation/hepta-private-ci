# Qualifier timeout evidence retention / 超时失败保全修复

## 中文

三文件修复给两个 qualifier 接入同一个仅依赖 Python 标准库的项目 helper：真实 TimeoutExpired 发生后先保存原 stdout/stderr 字节、异常和实际阶段耗时，再继续抛出原异常。普通非零退出仍拒绝；保存原件时的次级错误单列，不能覆盖原超时。两个 worker 的 AST 与原件一致，原 **1800 秒期限不变**，没有自动 retry、旧 body、模型或 native 资格重放。

唯一实际四项 fixture 控制的原结果为 **3 PASS / 1 FAIL，外层自然 exit 1**。T01 超时、T02 exit7、T03 exit0 通过。T04 的 helper 正确保留超时、两条 35 字节非 UTF-8/NUL 原始流及目录冲突错误，但测试错误地期待 IsADirectoryError；create-only open("xb") 实际返回 FileExistsError(errno17)。原源码、断言、失败和完整 stderr 全部保留。

随后仅运行已审阅的**只读原件核验器**，自然 exit0；它验证了同四组实际行为及 T04 的 EEXIST，不启动 child、不导入 helper、不执行模型。首轮仍是 3/1 与 exit1，不能写成首轮四项全过。39 个原文件和六个目录（包括真正的 T04.PROCESS.json 冲突目录）前后逐字节/类型核验；17 个源码与 Python pins 前后相同。新 capture 身份独立于旧 body/session source pins。

首轮工具 wall 6.972073372 秒；owned harness wall 6.552306792 秒，wait4 CPU user/system 为 0.429726/0.136462 秒，Linux peak RSS 25216 KiB。只读核验工具 wall 0.141243321 秒，内部读取 wall 0.072023393 秒。嵌套 wall 不相加为 CPU；full_lifecycle_cost_complete=false。没有模型速度、效用或生产部署结论。

三份源码已由 HCSN 作为唯一 writer，通过普通 Git 提交 `226365e3f3b20dcc6547acce5037250bc201cade` 应用；提交前后逐字核对三个受测源码摘要。原始封包及其 `source_git_applied=false` 保留封包时点，后继实际应用回执明确为 true，SHA256 `c231ae73108e151dda9fc0c383e53b1fc1eb621468871c7cf9f4b7e611156b44`。固定基线为 `6f9c1d5adba582098378573a56cee66a112c15ec`，SOURCE.patch 为 8337 字节，SHA256 `6d31ef8331d6afb5003c412635a11eb13ce51d4e1481e56523012f08a7ebe49f`。原 V1 和首次失败均未重写；三份源码的实际执行验证仍是前述 Linux 控制，不把提交行为当作重新测试。

## English

The three-file repair preserves raw timeout output, the original exception and actual elapsed time before propagating failure. Nonzero exits and secondary evidence-write failures remain refusals. Both original workers and their **1800-second limit are unchanged**. There was no old-body, model or native-qualification replay.

The single actual fixture run remains **3 PASS / 1 FAIL, outer exit 1**. T04 failed because the checker expected IsADirectoryError, while an exclusive-create open against the existing directory returned FileExistsError (errno 17). The helper retained the original timeout, both raw streams and the secondary error. All original source, assertions and failed receipts remain unchanged.

One separately reviewed read-only collector exited 0 and verified the four already-recorded behaviors. It ran no child/helper/model and did not reclassify the original gate. Its readback preserves the original 3/1, exit1 and costs. This is a local evidence-retention repair, not proof of model utility, training acceleration or global production closure.

## Package

The archive contains the exact three proposed repository files and all preparation/run/recovery originals, including the directory collision as a directory entry. MANIFEST.json binds each member to its original path, size and SHA256; DELIVERY_RECEIPT.json binds the archive and complete member readback. The actual Python 3.12.16 executable was hash-checked before/after (SHA256 ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796); the interpreter installation is referenced, not copied. File fsync does not imply directory fsync or a multi-file crash transaction.
