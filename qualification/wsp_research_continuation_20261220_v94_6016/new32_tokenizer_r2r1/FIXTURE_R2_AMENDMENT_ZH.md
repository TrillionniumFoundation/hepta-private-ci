# R2R1 导入保护资格夹具的第二版提案

第一版唯一执行已终末 exit 2：8 项测试中 7 项通过、1 项 error，0 failure。原始结果和完整进程回执保留，不覆盖、不重新运行；尚未执行远端 stage、下载恢复或 tokenizer。

错误来自夹具的标准库路径隔离顺序。它将 `sys.path` 缩至新建空目录后调用 `importlib.invalidate_caches()`。当前 Python 3.12 的 `PathFinder.invalidate_caches` 在 `_bootstrap_external.py` 1457 行按需导入 `importlib.metadata.MetadataPathFinder`，后者需要 `csv`；此时标准库路径已被移除，所以首次 absent-framework 测试在进入 body 前报 `ModuleNotFoundError: csv`。finally 恢复路径后成功清理，因此其余七项完成。这项失败不证明生产 guard 的 absent 路径通过。

提案仅把缓存清理移到路径隔离前，同一 try/finally 保护和隔离后的测试 body 原样保留。每个 case 使用新的 TemporaryDirectory；涉及 inert 文件的写入已发生，随后缓存失效，再改变路径并发现模块。8 个 test_* AST 全部逐字结构等同，不新增或者减少断言。退出时仍先恢复原路径和 meta_path 再清理。

新夹具使用独立 `guard_finite_qualification_r2` 输出目录和新源/请求身份。限制仍是 CPU 2/3 秒、AS 256 MiB、FSIZE 256 KiB、alarm 5 秒，8 项测试，真实 framework/tokenizer/model/network 调用均为 0。累计夹具最多两次（第一次已失败，第二次尚未调用）；不能将第二次称为原第一次重放或抹去旧成本。

生产 worker `bc95df54...`、manager `8dfd22fd...`、恢复 spec `801badf1...`、8 件 source stage 和恢复请求 `425e6cfb...` 完全不变；H 科学源、462 tokenizer API 与所有运输/CPU/时间预算不变。第一版失败使原条件 stage 门未满足。须由根审批准新夹具一次执行；仅新夹具权威 exit 0、8 pass、来源和资源门闭合后，才能采用原冻结 stage 与恢复请求。

本修订是 source-only 准备，未执行新夹具或任何远端操作。
