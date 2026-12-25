# R8 首次导入诊断：独立源码复核

根审阅对象为 COMPLETE_CANDIDATE_MANIFEST.json 的 22 个源/冻结文件和 3 个执行文件；源 freeze 为 76afa139232ab48ac9a30d850d2c73ece5aeed3ed7f672c8e2ff6babfe8a8b34。

已逐段阅读 worker.py、launch.py、bootstrap_template.py、build_payload.py、stage_bytes.py、两个执行协议，以及已资格 R8 worker 到本候选的差分。该复核接受当前 imports-only 候选，不代表已经执行 provider。

实际只读检查 94f722 退出 0：25 文件的 bytes/SHA256 与作者清单相同，15 个 Python 文件 AST 可解析；未导入候选、未构造 fixture、未分配 GPU。

独立 AST 比较确认，worker 从初始化至首次 imports_closure 的语句与原已资格 R8 worker 相同，唯一归一化项为关闭检查截止 3470→1260。finally 也在同一项时钟收紧后保持一致。该归一化不修改实际源。

首次 imports_closure 成功后的五条语句只检查原 setup 截止及错误标志，记录独立诊断字段，然后 return。run 的 AST 不调用 native ABI 资格、meta/tokenizer 构造、TensorInstaller、checkpoint HTTP、stream_checkpoint 或生成循环。

launcher 分别要求真实子退出、清理完整、diagnostic_completed、精确 scope/零直接模型调用、原身份/闭包/overlay检查及 provenance_imported 阶段；没有将其替换为旧完整骨干成功条件。早失败的外层请求/forward 仍保留 null。

与 R7 的不同源恰为 worker、launcher、两个协议和已通过有限资格的 loaded_closure；原 30 输入身份不变。没有新增允许路径、设备、网络、依赖版本或账号。

所记零模型调用描述该源直接执行路径；原 imports、RapidFuzz 小调用及 CUDA 初始化仍有真实成本。有限 12 case / 14 observe / 177 check 的闭包诊断资格不覆盖真实 Colab 全部依赖，也不证明本次会复现 R7 的具体缺失模块。

发布后仍需核验完整 22 件 Git 原字节、实际远端 ref、真实 publication receipt、53 角色 payload 和当前官方资源计划。受管关闭、provider 实际终态、完整结果采回及正常 release 分别记录。

本次审阅为静态代码与精确字节核验；科学执行、provider allocation、checkpoint 请求及模型 forward 均未发生。
