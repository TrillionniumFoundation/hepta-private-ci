# 当前继承限额：一次只读快照

本包保留原 job `1a2c56ba221-49c7-1d7fd` 的源码、原 stdout 和公开执行回执。三份文件从 v2 证据目录逐字复制到独立包，没有新执行。它读取的是该新进程当时的资源限额，不是已退出 v1 进程的追溯测量。

原作业 succeeded、exit 0、output durable；同 x230 `/usr/bin/python3 -I`，外层 512 MiB、CPU quota 100%、nice 10、180 秒。脚本没有 setrlimit、parser、运行时启动、native patch、HIA、restore、模型前向或文件写入；stdout 和进程日志由原 H 作业管理器留存。

| 项目 | 读取的 soft | 读取的 hard |
| --- | ---: | ---: |
| RLIMIT_AS | unlimited | unlimited |
| RLIMIT_CPU | unlimited | unlimited |
| RLIMIT_NOFILE | 1024 | 1048576 |
| RLIMIT_CORE | 0 | unlimited |
| RLIMIT_FSIZE | unlimited | unlimited |

`-1` 是该 Python 的 RLIM_INFINITY。原 `proc_self_limits`、cgroup、nice 与修改前 CPU affinity 计数均在原 stdout 中保留。quota 100% 不等于这个只读脚本已经固定到单个物理核；它没有执行 affinity 修改。

快照结果 2,216 字节，SHA `8f613ca97d0141af34ab0c33ef56d8ce5d254daabbc3094b7142cd094d0a66fc`；执行回执 SHA `ecebfed63c7378ad77c3e66de334d37e281c5d6cf59a391c373f575f22afa938`；只读源码 SHA `7253ed57f80f0d08065fcfb6e71724e56d209f8181a3c487790b57a5eb99b8a6`。

固定旧 parser 的五项目标和源码证据在独立 `conditional_parser_limit_audit/`。这份快照与 v1 的明确 FSIZE 硬限额冲突共同指导 v2 的兼容性门，但不单凭当前读数断言 v1 第一个失败的 syscall。v2 运行时还再次读取自己的五项前后限额，不把本快照永久视为准入许可。
