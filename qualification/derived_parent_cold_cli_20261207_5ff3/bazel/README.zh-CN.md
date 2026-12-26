# 原Bazel lock gate证据

original-just-gate/记录实际 just bazel-lock-update 的原argv、完整stdout/stderr及exit0 receipt，用时128928837541ns。原recipe执行bazel mod deps --lockfile_mode=update，Invocation52e39398-25df-4af6-965c-61768693dd71。input-identities.json记录MODULE、lock、Cargo lock及本次相关crate依赖文件摘要，均与已冻结Stage6 HEAD相同；MODULE.bazel.lock未改变。

original-pinned-llvm/记录原release URL、8个标准Range、完整171128113B整包原SHA2560a120cd02aa4319887b938ed98f34907563e9b4bcdd4a2aed23a1a05dd5a8157验证。normal-cache-fetch/是独立workspace经Bazel正常http_file+distdir fetch的真实输入/日志/退出0；无手工cache条目、改pin、关闭hash或依赖检查。previous-attempts/保留早前已有部分/失败/中止原日志；缺receipt时不伪造退出码。

仅关闭lock-update gate，不是Bazel全构建或全测试资格。platforms/rules_cc requested/resolved版本warning仍保留。未归档下载redirect签名headers、私钥或171MB源码包。
