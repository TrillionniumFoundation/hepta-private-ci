# V4 scoped-test 接线：原 carrier/STDIN 到达后的绑定附录

## 新收到的实际原件

ROOT交付的历史scoped request为c0b765448729ccfd4c3758ad58e47f3637fb07ad（5596 B，SHA d91a0739…），原stdin为cce538fca23f398f0ab56213b4f43dee36d68db7（12429 B，SHA fdcb6e76…）。本作者已正常Git完整读回并核全部身份；request.args[3]与原3775 B launcher全文相等。

原包DEL b6a52a26a903eddc5cdc10d724767f7c5e136770及候选source 2baf032a37f73b4c9da64fd9cac61c4cd7d07ee6均保持原字。本附录收紧此前待明确的绑定信息，不覆盖旧模板中的历史pending状态。

## 可原样保留的具体设置

原记录明确：

| 项 | 原值及新约束 |
|---|---|
| executable/args前缀 | /usr/bin/python3，-I -B -c |
| 全测试argv | just test -p codex-state -p codex-goal-extension -p codex-agent-extension --test-threads=2 |
| CARGO_BUILD_JOBS | 1，保留 |
| timeout_seconds | 7200，保留 |
| memory_max_bytes | 12884901888，保留 |
| cpu_quota_percent / nice | 400 / 15，保留 |
| allow_job_network / allow_detached_fallback | true / true，保留原允许状态 |
| cwd / worker default_cwd | 原cwd为null，记录的default为/home/qian-qi；launcher在exec前仍切到repo/codex-rs |
| V8环境 | 原两项RUSTY_V8_ARCHIVE与RUSTY_V8_SRC_BINDING_PATH完整路径和SHA保留 |

唯一显式环境改动是CARGO_TARGET_DIR由旧共享ndu-supervisor-gates目录改为：
/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/f49_native_target_v1。

request声明的env只有CARGO_BUILD_JOBS、CARGO_TARGET_DIR和V8两项，没有声明CARGO_BIN_EXE或NEXTEST override。本包保留这份声明，不伪称已经取得宿主整个effective environment快照。候选仍在运行时核任何已存在的native alias与新artifact一致。

原stdin的27个完整source row objects、两份V8 row objects及MODULE.bazel.lock已原样复制到INPUT.partial.json。27路径不包含justfile、shell/nextest脚本或nextest配置；原完整status门仍会拒绝新出现的其他修改。没有改变timeout/retry/skip/fixture权限或选择范围。

## 仍不能填的项目

ROOT已明确V4 native job为1a298ac45ac-d253-38da，但其整体RESULT和终态尚未收到。本附录仅据该明确ID填写待核的exit.json路径与job_id；bytes/SHA/Git仍为null。不能用已完成的几个child build推出整个V4成功。

七个原生名称保持：
bwrap、codex、codex-code-mode-host、codex-execve-wrapper、codex-linux-sandbox、test_stdio_server、test_streamable_http_server。

这些名称来自原完整stdin。新的artifact对象、完整bytes/SHA、路径、profile/fresh/mode等记录必须取自V4真实RESULT。旧shared target上的字节值和nlink=2不能靠路径替换当作新记录。bwrap_resource.destination同理。INPUT.partial中artifacts、expected_links与资源字节针仍未填。

V4结果的source_pins还须与这27个原完整对象逐项比对。若只是元数据字段不同，也应保留实际差异并单独审阅，不能剥去字段来迁就比较。候选源码的built.source_pins == spec.pins没有放松。

## 新request的身份边界

已生成的PROCESS.binding-basis.json列出原carrier中可保留的字段及唯一两类值变化：args[3]换成既冻4734 B候选源码，env.CARGO_TARGET_DIR换成私有target。所有其他列出的参数与原值精确相等。

该文件明确不是可直接传给H的raw request。ROOT仍需按当前工具schema组装唯一新请求，并绑定最后完整stdin。旧worker生成的job_id/job_dir/nonce/digest/stdin_path/unit不能复制成新请求身份。

三个角色不可混同：

- 历史scoped request的job是1a298a2782a-d253-37f6。
- 待接收native V4 build的job是1a298ac45ac-d253-38da。
- 新scoped-test job尚未产生，必须由ROOT另行一次正常创建。

新输出仍独占创建f49_original_scoped_tests_v4_private_target_v1，不复用旧测试目录，不删除任何历史失败。实际V4 RESULT、terminal、七artifact/resource/current links全部核完，才可在另一个concrete INPUT中置execution_binding_complete=true；当前false让源码在任何Git/preflight/test调用前拒绝。

## 范围

这是追加的普通文本/身份元数据绑定，不是V4实际构建接收或测试成功。没有H、编译、测试、Python import/AST/compile、工作树或ref操作；没有重发旧job、修改在建target或等待锁。ROOT唯一实际调度。源未再修改，下一步只剩真实结果绑定与最终request复核。
