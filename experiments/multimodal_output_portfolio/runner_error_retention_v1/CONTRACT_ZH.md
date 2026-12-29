# 两个运行包装器的独立错误保留继任

## 交付与实际范围

父本是固定 main `28cb55193e2fb9373c293635dd464d9910f3790b` 的 `stochastic_finite_ndu_v1/execution/science_driver_v1/RUN_STAGE.py` 和 `SCIENCE_PIPELINE.py`。完整 before 与各自原 pin 随包保留。两份候选写在独立目录，未修改原 checkout、任何冻结 Rust/Python 科学核、输入、旧结果或普通 Git ref。

当前候选 RUN_STAGE 为 288 行、SCIENCE_PIPELINE 为 257 行。分别提供完整 before/after 和独立补丁；每一修改单元不足 500 行。共同的错误／写入／读取辅助体在两文件中原字相同，避免给原 `-I -S` 单脚本入口加入未部署的新 import 依赖。不使用 `__future__`。

**本次实际资格只到新包装器的标准库故障路径。** 完整科学 pipeline 没有运行，没有生成或派发新的科学 H 请求。原始科学 argv、148 个输入身份、26/22 个 valid/malformed 菜单、36/139 个 exact/decimal 计数、120 秒内部资格、165 秒父包装器、512 MiB scientific AS、单核 affinity、30,000 ms／10,000,000 operations 的原科学约束均保持。

候选中的既有基线目录、freeze、retained binary 检查是继承源码合同，不代表现在允许向那个历史目录写入。若以后接新执行，必须使用新的独占 gate_directory、精确候选 payload/pins 及完整原科学输入绑定。历史目录、旧 request/key 与科学入口不会因本维护包重新执行。继承的 `scientific_reexecution` 标签并不是本包运行了科学入口的证据。

## 第一错误与次错

`ErrorState` 首先保存同一进程中第一次异常对象及其原 traceback；随后记录失败的 phase、类型、消息、格式化 traceback 与 process-local object_id。正常的异常传播不会重复成为新的 late error。重抛保留原对象，允许 Python 增加重新抛出的栈帧。wait 超时在 stage receipt 中仍记 exit_code=124/timed_out=true；由于原 TimeoutExpired 被重抛，Python wrapper 的外部退出状态通常为 1。这两个字段不能混为同一个退出码。这里不声称跨进程的数字 object_id 认证同一个异常对象。

写入、fsync、close，以及信号、等待、进程组观测、各日志流的 flush/fsync/close，分别记录自己的结果。已有 primary 时后续错误追加到 late_errors，不替换 primary。异常字符串／traceback 格式化自身失败也不能替换已经保存的首个对象。

child preexec 与父进程是不同的对象域。preexec 资源文件写失败时，子进程尽力保存自己的诊断文件；父进程仍保留 Popen 实际返回的原异常。不能将父端 SubprocessError 假称成原子进程异常对象。诊断文件未成功写出时没有完整子错误文本的保证。

## 精确 IO 与 cleanup

- `os.write` 只按其**实际成功返回的正字节数**推进 offset；短写继续写未完成后缀。0、非整数或超过剩余长度的返回值拒绝，不忙等、不把它计为完成。
- 文件先 create-only 打开；最终反复更新的 pipeline receipt 保留原覆盖语义。每次写入记录 requested/written/opened/fsynced/closed/complete。失败部分不删除、不补成成功文件。
- fsync 失败仍独立尝试一次 close；close 失败不重试同一 fd，也不声称 fd 已关闭。只观察一次成功 close 才写 closed=true。
- identity 与配置/cgroup 读取显式分开 read 与 close，避免 close 覆盖已经发生的 read 错误。单独、预期的 `/proc` 项消失仍按原合同忽略；若还伴随其他 cleanup 错误，则错误记录保留。
- process group 信号、leader wait、descendant 检查分别执行。任一未闭合，cleanup.complete 和 performed_before_artifact_reads 不会因“已尝试”变成 true。Popen 尝试失败但没有得到 owned identity 时，cleanup 保持未知。
- stdout 与 stderr 的关闭独立；一个流清理失败不跳过另一个流。若 child 未能确认停止，不进行后继 artifact 身份读取。
- 最终 receipt 的正文是写入前快照，不自证自己的 fsync/close 成功；父端还必须结合真实 wrapper 终态和持久日志判断。写入失败后的原始错误可能只存在进程内或 stderr，不能保证故障文件系统仍能保存完整 JSON。

## 外层 TimeoutExpired 双流

`capture_wrapper` 先保存真实 `TimeoutExpired` 对象，再分别保存异常自带的 stdout/stderr bytes。`None` 是未返回观测，不能伪造成完整的空日志；`b''` 是实际返回的零字节前缀。超时两流始终标 partial=true、EOF_confirmed=false。

一流写失败，另一流仍尝试保留；保留辅助体自身抛错时也记次错，再重抛原 timeout。wrapper exit_code、后代 cleanup 等未知项保持 null/false；不因为父级 `subprocess.run` 返回异常而推断独立 session 的科学后代已经回收。

正常完成的非零 child 返回码、stage receipt、stage 报告的 first/late errors 在进一步 domain-success 判断之前先接入 record。不能只留下后来出现的 AssertionError 而丢掉实际 child 失败报告。

## 新的有限本地回归

第一次源稿执行了 24 个用例，24/24 PASS，2.411339 秒；原源、freeze、launcher、START、RESULT、stdout/stderr 全部放在 `history/first24/`。其后静态复核明确发现：配置读取仍有隐式 close，以及 timeout 保留辅助体自身异常应再保护。因此实施小继任并加 3 个必要用例，原 24 个行为用例保留，最终 27/27 PASS，2.262188 秒。

最终封包前又发现一个明确 schema 缺口：stage 在 run_owned 之前的源准入失败还没有 exit_code 字段，父 pipeline 读取该字段可能先产生 KeyError。最终继任初始化 typed null/false 的 exit/launch/cleanup 字段，父端用 get 记录原 child 状态，并增加 1 个准入失败回归；28/28 PASS，用时 2.307876 秒。前一完整包 `2f32e47fcdc340ae6f59d6724c267bfcf8002eec` 及其 27 项原件保留，不覆盖。

累计是 **79 次测试执行、28 个最终定义、3 个小型真实子进程**，不是只执行一次 28 项。三次真实子进程各自只写固定 stdout/stderr 字节，再由标准库 2 秒 timeout 终止；没有子孙进程、模型、网络、Rust、Torch、native kernel、求解器、FD 或科学计算。其他 Popen、killpg、资源/IO 故障均为 mocks，假 PID 不用于真实信号。

每次本地回归单独限制 60 秒 wall、30 秒 CPU、512 MiB AS；峰值 RSS 分别 23,488 / 23,340 / 23,440 KiB。完整测试记录与三个原始测试 runner 双流保留。小子进程的临时前缀文件由测试逐字断言后清理；本包不把重新写出的固定文本冒充额外的原物理日志归档。

最终回归实际 RESULT 为 5,408 B / SHA256 `5ef500dbf4d957694af66176fc5ae0a6d65afcfc66c8b34527d39ceddbbee673`。三轮各自 source_before/source_after 完全相同。所有已知异常注入均属预声明成功判据，不把它们算成真实科学失败或新科学通过。

## 仍未升级的范围

没有运行完整远端 wrapper+真实 cgroup/科学 child 链，故本包不是新 Rust/native/science 资格。没有保证外部强杀、OOM、解释器退出或存储设备故障之后一定有完整 receipt；也没有从不可观测的进程组推断 quiescence。旧全部负结果、TimeoutExpired、科学账本和源资格保持原样。
