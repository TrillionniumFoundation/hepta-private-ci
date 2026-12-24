# v5：实际 Git 所需的单一字符设备例外

本次仅准备源码，未执行 prepare、metadata、Landlock probe、build、Native 或旧 Rust tests。

## 实际 v4 失败保持原件

prepare_owned 的 H1a2a591d37a-d253-17128 实际 exit 0；2511 个缓存文件共 411184266 B 和 47 个 harness 文件共 1174726 B 已复制并核验。
core_metadata 的 H1a2a593948a-d253-17157 实际 exit 1，完整/持久/terminal confirmed 且外层双 EOF。首个 Git 子进程真实启动并 returncode=128；没有 launch_error。
其 77 B stderr 为 Git 打开 /dev/null for reading and writing 的 Permission denied；SHA a917cafad43c63ff138674e2a6fdd03e23419ecf8c0edde49f6c170d0c7d63e7。
原 core RESULT SHA d90615364e096bd3ecc4f18c30a94aee4b84deb625226a676a5b2dd23830d34d；0 Cargo、0 state AUTH、0 state metadata。该失败没有被重放或改写。
公共原件目录 /home/qian-qi/.cache/ndu-native-offline-admission-execution-review-282018167c22-v4；MANIFEST SHA c0598448e6bd3371a2b01a2f0c3165c9af255070301bfc981d00aa5c97972ff7。
独立事后 18 项 Native 和原 lock 身份核对全相等，仅作为新的旁证；不补填原失败阶段缺失的 native_after。

## 精确权限变化

唯一运行源码差异在 source/isolate.py：先核 canonical /dev/null、lstat 非 symlink，再打开 O_PATH|O_NOFOLLOW|O_CLOEXEC fd。
fstat 必须是字符设备且 st_rdev=makedev(1,3)，前后 lstat 与 fd 的 st_dev/st_ino/st_mode/st_rdev 必须相同；持有 fd 加入 LANDLOCK_RULE_PATH_BENEATH 规则，只允许 LANDLOCK_ACCESS_FS_WRITE_FILE。
这是对象规则而不是 /dev 目录规则。fd 保持至 restrict_self 返回，任何核验/添加规则/prctl/restrict 失败均保留失败，无放宽或无隔离回退。
该字符设备写入不保留文件内容。本例外不授予任何其他文件或目录的写权限，也不改变原网络 deny connect/bind、原 Native 只读内容保护、未处理的元数据边界或预算。
不能声称“写权限完全未变”；实际变化将在 isolation.write_exceptions 中记录已观察的对象身份。代码未对未知设备或符号链接给容差。

## 保持不变与后继门

bounded_process.py、owned_copy.py、supervisor.py 与 v4 逐字相等。stdin 只读 fd 修复保留。
缓存仍固定 v2 已成功复制且全量再核验的 2511 文件，不扫描新缓存、不联网、不修改依赖、不提高任何预算。
当前根和各阶段 stable key 唯一后缀 v5。三阶段按原先成功条件串联；失败/UNKNOWN 不重放。源码发布和独立明确授权之后才可执行 REQUESTS。
后继 core build 300 秒/2 GiB/100% CPU、state build 900 秒/4 GiB/200% CPU 未获执行授权，原目标源和旧 tests 保持原字节。
