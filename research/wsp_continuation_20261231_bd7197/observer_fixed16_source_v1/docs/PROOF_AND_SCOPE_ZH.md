# 原失败的可证明范围与最小观察补丁

## 1. 固定来源和实际链

本补丁基于实际读取并保全的 adapter 原件：hepta_colab.py，66082 字节，SHA256 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756。绑定的官方 ContentsClient 原件为 3026 字节，SHA256 eaf42ca4ab3acf0b3cf1b9709897278948df55f60b08e5b996178d406fc6b3b6；原 phase-v1 与 PUT 观察器原件随 baseline/ 保存。

已保存的 40 条原 journal 先记录四次 archive_put RETURN，再记录 archive_readback_verify RAISE，后者只留 builtins.OSError。原 Engine.run 控制流只有在 _stage_private 返回后才调用 science_wrapper_execute；结合完整原链，本次原调用未进入该科学入口。原 submit_attempts 仍为 1，不能写成零派发。

后来的正常 stage-inspect 对 stage_claim、stage_archive、runner_request、runner_status 各读取一次，均为 ABSENT_THIS_READ。它是四次非原子当前观察，不能倒推历史上传没有发生，也不能证明历史远端子进程已停止。原身份仍须按官方 cancel/inspect/reconcile 流程收尾。此补丁不实施这些操作。

原完整捕获与部分输入 custody 已在 Library 保存：Symmetry_Original_Upload_Readback_Diagnosis_And_Partial_Input_Custody_v1.private.zip，1623198 字节，SHA256 8794a0f072bda9aecd2ba19d4702b38cc3b044543455ee3ec05821cec6f68fb1。该包包含完整 40 条捕获，但原 800507 字节输入包只取回前 458752 字节；不得把该前缀称为完整云输入或完整本地输入。

## 2. 静态不能确定的根因

PUT 与回读均使用同一 destination = str(stage / 'inputs.zip')。实际 private 上传使用 262144 字节分块，标记为 1、2、3、-1；官方 ContentsClient.upload 的单块实现不是这条实际 private 上传分支。原请求方法将 path.strip('/') 后保留斜杠 URL quote；此前 claim 的读取返回并不支持“所有此类路径都错误”的结论。

四个 PUT RETURN 证明四次调用经过当时的正常返回分支；该分支要求 2xx，并完成当次响应上下文，但不证明整包在后来仍存在、不证明服务器提交语义符合本地设想。未保存原响应语义，不能宣称服务端 chunk 协议兼容已被验证。

read_bytes 的可达失败点包括 TemporaryDirectory 创建/进入/清理、ContentsClient.download 内的 HTTP 请求与 JSON 解码、base64/文本转换、本地 open/write/close，以及 stat/read。原 journal 没有 errno、HTTP 状态、错误消息或具体子阶段。因此目前不能静态证明路径、下载或分块缺陷，也不能把 OSError 猜为磁盘满。当前磁盘可用量不等于失败时状态。

## 3. 补丁保持的行为

影子副本仅新增观察模块导入、Contents GET 的有界阶段/状态钩子、read_bytes 的有界阶段钩子、PUT 返回数和原 readback callback 的观察作用域。原官方 ContentsClient 源文件、原 HTTP method/path/query/body、timeout=(10,30)、stream/redirect 策略、response cap、分块字节与标记、所有 private.require 和 phase-v1 调用次序均保留。原 readback 的长度与完整 SHA 相等条件逐字不变。没有新增 HTTP 请求、retry、cancel、release、SQL、账号、profile 或 selector 写操作。

readback observer 仅在已经通过原 claim/输入验证、四次实际 PUT 均返回以后启用。它的 private-inputs-v1 路径由绑定 job id 精确检查。其他命名空间不被观察，不从此获得任何准入。

TemporaryDirectory 的构造现在单独置于观察作用域，以区分创建错误；原 TemporaryDirectory 对象仍原样进入并负责清理。返回值仍要经过原上下文退出。记录可以区分 HTTP 还没有状态、状态已收到但 body/JSON 失败、下载返回后的 stat/read 错误、以及成功 read 后清理失败。download_to_local 内的局部 open/write/close 不作虚假的单 syscall 区分。

## 4. 失败透明性与私密边界

每个观察上下文的 __exit__ 始终返回 False；原异常通过原 raise 路径传播。观察器自身的绑定、序列化、写入、fsync、读回错误只降低观察留存，不能替换原异常或跳过原验证。它没有重新上传/恢复权限。普通 Python 内存耗尽或解释器损坏不被提升为完全透明的形式保证；该范围与非敌对、已绑定源码的组件假设一致。

私有记录用 O_EXCL、O_NOFOLLOW、0600、原 journal 根目录、实际 fd 身份核对、os.write 循环、文件和目录 fsync、逐字读回；已有文件拒绝覆盖。它保留精确原远端路径、输入字节/哈希、固定阶段、HTTP 数字状态、类型化错误/errno 和有界异常关系，不读取错误字符串、repr、traceback locals、响应 body、headers、query 或 credential。

公共 stderr 仅固定字段白名单：job id、输入/代码 digest、输入字节数、PUT 返回数、GET 状态、固定阶段、白名单类型、数字 errno、固定原因枚举、私有观察留存状态。它不包含原路径、session/kernel/endpoint、响应或异常文本；一次最多 4096 字节的 best-effort os.write，不因短写而重试，更不称其已持久化。异常类型模块不在固定白名单时公开为 REDACTED。

成功的 readback_callback_returned 只说明原长度/SHA callback 返回，不等于整个任务、云释放或端到端工作流完成。所有 retry/release/resume/scientific_dispatch 权限字段恒为 false。

## 5. 16 个固定模拟病例及真实保证范围

每例使用相同合成字节，对 baseline 与 patched 的原三个 method AST 各调用一次。官方 ContentsClient class AST 保持原字；HTTP、临时目录和本地写入由明确 mock 接口替代。没有真实 SDK 导入、网络、云任务、私有输入或科学函数。32 次模拟上传入口与 122 次 mock PUT 返回是未来执行期望，不是当前实测。

预先固定的一块/四块成功、transport EIO/无 errno OSError、404/503、JSON 错误、临时目录创建、写入 ENOSPC、stat/read/cleanup EIO、等长哈希不符、诊断 sink ENOSPC/已有文件与 hostile exception text，覆盖本次已知的失败类别及保密边界。所有病例都比较原始请求 method/path/query/payload/顺序、chunk 复原字节、phase 顺序和原输入验证次数；注入异常额外核同一异常对象传播。原版错误输出保持，不为了使补丁通过删除失败病例或降低门。

有限模拟通过仍不能证明实际服务器的 chunk 提交/Contents 语义、端到端云成功、历史根因或正常停止。它只验证固定输入/故障注入下的观察补丁契约。当前未执行该模拟。

## 6. 后续采用条件

本包不是安装器。不得将它写入已安装 release，或继续原未知身份。真实采用需要管理员正常发布新的固定 release、源码/依赖/环境绑定、独立审阅，以及新的正常请求资格。原失败与当前 UNKNOWN 历史保留；正常 cancel/reconcile 由 Root 单独执行。此处不改变旧 admission 或旧 phase capture。
