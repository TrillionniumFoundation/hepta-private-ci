# Iterative J `/data` 迁移独立窄审

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY_STORAGE_DELTA。所审三处来源差分及完整 source-only 安装器未见确定执行阻断。** 这不是候选训练或目标改善结果；本审没有运行安装器、数学模块、H 作业或 Git ref 操作。

## 精确范围

新源 MF `20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775`；父 MF `b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553`。全文阅读新 HANDOFF、2404 B 完整差分和 14391 B 安装器（SHA256 `aef4409b4f2fae69ba743982a3901456b34402c98b39dedbdade6e73a3a38448`），并核正式 normal 的原 source、stdin packet 和参数。

全部 782 payload 的新旧字节与各自 MF、783 成员完整新 ZIP 均核同。只有 `source/iw_contract.py` 和两个模板改变；779 payload 原字保留。完整 ZIP 为 5,062,445 B，SHA256 `bba10e4a163ab7248b3634fe4a4748cf2d302a3559224436a481415061e3d7d5`。本次 2359 项身份/元数据检查通过，只对改变的 contract 和完整外层做 2 次 AST-only 检查；342 AST 是安装器将来执行的全源检查数，不冒称本同行重复运行了它。

## 来源与目标语义

KEY 和 ROOT 显式转到独立 `/data/HeptaRuntimeTasks/ndu-shared-W-iterative-J-29c21622-data-v1`。binding/output/root-review 路径及 normal cwd/key 同步。home 中的旧 source、已接受 W、输入、venv、模型和原实际失败保留原位置。proposal、acceptance、两轮/四端点上限、1/16、J-only 端点门、四 H 报告及 64 GiB free-disk 门没有改变。

## 安装器与耐久性

先完整读取固定 b60f MF，再核原全部 783 文件的内容、EOF、fd/path stat 身份及 source namespace。新 manifest 的路径集合必须相同，且 changed 集合恰为这三件；另外核原 d7 parent MF。只有新命名空间可创建，文件用 O_EXCL/O_NOFOLLOW，逐文件完整写入、fsync、原字读回。未改文件在复制前再次核源 stat；结束后原 783 件再次完整扫描并与 before 比较。

目录 dirty 集合按深度从深到浅同步，每个实际变更批次只同步一次；包含新 root 的既存直接父目录，不递归重复同步无改动祖先。每个目录 fsync 前后及路径均核同 inode/设备/模式/owner。最终 target 完整 inventory 必须逐字/stat 等于已写 copied 集合，不能因有结果摘要就承认漏件。SOURCE_MANIFEST 和全部 342 Python 的 AST 条件仍是最终成功合取的一部分。

## 时间、资源与失败

安装 work 300 s；work 计时或 CPU soft 到期先永久标 expired、武装同一 `min(entry+360, close_start+60)` 硬截止，再抛异常。closing 只使用 closing guard，不重发 60 s；硬截止及最终出口均 `_exit`。CPU 240/300 s、AS 256 MiB，正式 normal 420 s/256 MiB。source packet 1 MiB、单件 16 MiB、完整 source 32 MiB 和 5000 tree-entry 上限保留。

失败时保全已写前缀及目录同步结果；到硬截止仅保证已持久前缀。最终报告写入/同步失败会令 stdout 成功标志为 false、退出非零。正式准入仍须外部完整 normal 与最终原件同时成功，不能单看中途生成的 JSON passed 字段。没有自动重试、覆盖旧 root 或缩减源门。

## 限定

这里只证明冻结版本与安装路径的源码一致性和静态执行条件；实际新 root 的容量、权限、安装终态、完整候选执行仍由根的独立原件确认。同行初次 metadata 脚本误假定 normal 为 512 MiB，随后按实际原请求 256 MiB 更正；该审阅器假设错误另存，不是生产源码问题，也没有运行候选。
