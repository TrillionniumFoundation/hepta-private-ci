# Old33 Q56 内域查询：正常 Colab 首发的上传阶段失败

本次科学合同为固定 old33_08_train_07 的 319 状态、既有 403 个双 law Bellman 安全动作、坐标 56 的 4339 个 F32 字，以及最多 28 次完整 native seq48 查询。根节点只发送了一次原 EXECUTE。该科学合同没有改动，也没有另场地执行。

## 实际结果与业务状态

正常 EXECUTE 控制器 `1a29804b660-d253-3157` 已以 exit 0 完整退出，但它返回的业务状态是 `RECONCILIATION_REQUIRED`，原 adapter job 为 `93252a66-a313-4af7-8fce-4ab62d055953`，`submit_attempts=1`。控制器退出不能当作科学通过。

同请求普通 inspect 保持 UNKNOWN；普通 collect 控制器 `1a298096145-d253-3181` exit 2，明确拒绝为 `REMOTE_COMPLETION_UNCONFIRMED`。同 provider key 的普通 manage reconcile 返回原 runtime/kernel 仍 bound；普通 manage release 控制器 `1a2980d40a2-d253-31ba` exit 2，返回 `RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB`。没有直接 unassign、取消、修改账本、重发科学请求、轮换账号或释放其他 owner。

独立 metadata/source 核对可证明这个原 dispatch 没有调用科学 wrapper，也没有创建科学 child；业务 UNKNOWN、云端当前 quiescence 未独立证明、释放未成功三个事实仍然保留。源码推论不用于改写账本。

## 充分的零科学调用证据

完整 50,148 字节阶段链有 36 行、17 对完整调用。所有 canonical JSON、前后 hash、ENTER/RETURN/RAISE 关联、原 job 身份、profile/code/runner/private protocol 绑定均逐项核对。用实际完整 cloud source、原 intent 与 private contract 重建的 submission payload SHA 等于保存值 `3e8147958dfd822722e75b0dc71576f38e34b56045c33f64acbfbeccea344437`。

实际顺序是 prepare 返回、claim 校验返回、完整本地 archive 校验返回，然后第一次 `archive_put` 抛出 `requests.exceptions.ConnectionError`；异常向外传播为 `archive_upload` RAISE。当前已注册 adapter 59,339 字节、SHA `0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417` 的 `Engine.run` 在同一 try 中先调用 `_stage_private`，下一句才调用唯一 `science_wrapper_execute`。前句实际异常会直接进入 handler，跳过后句，再调用只读 `_refresh`。实际 sink 的 `Recorder.call` 记录 RAISE 后重新抛出原异常，不吞掉它。

原 private protocol 的 `prepare_remote` 只创建私有 staging 目录和 claim，再输出 `scientific_child_started:false`；它不运行科学源。178 字节原 IOPub 只有这一条 prepare 输出。原 controller 已 durable terminal，后续 inspect/collect 仅沿 status/refresh 观察。因此零科学调用结论来自实际完整阶段链、同 SHA 源控制流、原 payload 身份和控制器终态的联合证据，不是单凭缺少 marker 或 FileNotFoundError。

证明核对源码为 `verify_bound_phase_once.py`；实际输出为 `PHASE_AND_SOURCE_PREDISPATCH_REVIEW.json`。这个核对器只有标准库文件/JSON/hash/AST 操作，不导入 adapter、科学模块，也不调用 provider。

## 失败阶段已经缩小，网络根因尚未确定

本地完整 archive 1,174,499 字节、SHA `4521ed2cee8a259400e0d3b108aa57146d2960cfb4ef0ba2da29004338db208d` 已通过原 `local_archive_verify`。因此主失败不是本地 payload 文件缺失。

当前已注册实现已经采用正式 Jupyter Contents 分块 PUT，块长为 1,048,576 字节。这个 archive 按源码应发第一块 `chunk=1` 和尾块 `chunk=-1`；实际第一 PUT 已异常，尾块及完整 archive 回读均未到达。不能将本次描述为整包单 PUT，也不能凭两个不同大小任务的成败宣布存在某个服务器上传尺寸上限。第一块远端是否留下部分文件，现有回执不能确定。

之后 `_refresh` 的第一读取目标是原 `/content/hepta_jobs/<job>/status.json`；它返回 FileNotFoundError。阶段日志只保留异常 module/class，没有异常文本、URL、HTTP body 或 traceback。因此可确定它是上传异常后的结果状态读取阶段错误，不能从现有异常类精确恢复每一底层 syscall 或网络根因。未生成的科学结果与本地已验证 archive 必须分开。

## 成本与结果范围

实际有一次正常 EXECUTE 分派和一次远端 prepare，产生真实 claim 与 I/O。科学 wrapper、native head、模型、Actor、DP、优化器、训练、参数探针工件均为 0；不把 preparation、SDK、传输、管理和核对的成本说成 0。没有 28-query 科学结果，内域区间保持未求得；没有将别的线程的逆像或必要外域结果代填到本请求。

完整原请求、stdout/stderr、durable terminal、完整 IOPub、两个阶段快照、当前注册源码及原释放拒绝均保留。完整冻结科学准备已有独立 Library 原件：`libfile_fde3_f-9ba1351e68048191a82569e3cbb400e0_8da960a3c0b48191a74898256d846263`，1,374,935 字节、SHA `87f5d836f042c9585ccc86deacdf6e540f3c549988f9a38c0b117bd8cbd472c6`。本归档是本次失败的全部原证据，不构成重跑许可。
