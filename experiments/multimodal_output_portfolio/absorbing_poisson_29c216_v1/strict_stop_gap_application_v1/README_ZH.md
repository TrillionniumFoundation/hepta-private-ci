# Stop-gap：root 单次有理数代入入口

本包已 source-only 停改；只有一次 Python AST/compile 检查，没有导入入口或运行两行代入。完整证明在 `THEORY_ZH.md`，预算及保全次序在 `PROTOCOL.json`。root 可审阅后按 `RUN_REQUEST.proposed.json` 唯一执行；proposed 不是实际 START。

入口 `source/apply_stop_gap_once.py` 只使用标准库，完整读已保存的 finite-horizon ZIP、receipt 和 normal4。原档不搬动，不解包覆盖旧目录；输出为新 `actual_v1`。Fraction numerator/denominator 用字符串保全，旧正常原件大整数不经过 JavaScript Number。

顺序：核本包 MF/四成员并保存请求；完整原 normal/两流/receipt 与 ZIP53成员 SHA/CRC/EOF/命名空间、40源及前后清单；从 FULL_RETURN 两行引用定位四个 TRACE 原返回，先原字保存再核完整行/offset/长度/SHA/case/role/sequence；每行保存输入后形成 b、16b/95、新 upper、旧 interval 和新 intersection，完整 fsync/readback 后再检查数学条件；源前后相等且两行均通过才写 RESULT。失败退出1并保留异常及完整已完成前缀，不重试。

未来执行新增两个明确命名的解析有理数代入，同时核保存的 law/费用/均值恒等式；不新增 risk/QP/exp/sqrt/Euler/ODE/native/模型/评分。原 no-Stop 最优区间保持不变，仅增加同原现金坐标的解析上端与交集，必须非空；原科学状态不重标。

单进程，内部 wall45秒、CPU软15/硬20秒、AS256MiB；root 外层55秒；输出≤4MiB。无子进程、线程、网络或远端调用。实际时间尚未测量，预算不保证成功；资源失败需保留，不可提高门槛静默重试。

`SOURCE_ONLY.original.zip` 只含四个 source/proof/protocol/pin 成员与 MF，共5件，不复制24MB科学档。`SOURCE_ZIP_READBACK.json` 仅是源码包身份核验。未来成功要求进程 exit0、RESULT.status=PASS、2/2/2/2计数及全部所列小文件完整读回。

物理根 `/dev/shm/repo_audit_poisson_stop_gap_application_v1_29c21622`；canonical `/workspace/scratch/29c21622cfa1/repo_audit_poisson_stop_gap_application_v1`。目前无实际输出，0 H/Git，由 root 决定执行与持久化。
