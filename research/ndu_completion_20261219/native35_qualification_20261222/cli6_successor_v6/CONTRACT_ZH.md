# CLI6 v6：短目录与逐项原进程资格

## 固定任务与历史
本候选只执行原六个 AppServer/Cell/Native 测试。此前 unit29 已由独立 H 通过，实际 RESULT 为 1755097 B、e35cad1d057d8b8df6721dda944f312e286c8b9df6bf793c430b278c21966068；该原结果、三个实际 lib-test 和完整 10494 文件树是本次只读前件。旧 CLI6 v5 的三失败、三未尝试、exit 101 与两次已闭合 Owner 原件保持。新结果尚为 null，不把 unit29、旧 CLI6 或将来的 Native26 合并写成一次成功。

## 可定位的源码障碍
第一条链是原六用例的 tempfile::tempdir() → CognitiveTestHost::start → 进程 home override → AgentdControlServer::bind → 原 run_app_server。固定旧 TMPDIR 是 75 字节。即使不计随机临时目录，agent/fleet/run 的固定 ctl/app 地址也至少 123 字节；实际 tempfile 3.27.0 默认 .tmp 加六个 ASCII 字母或数字后为 134 字节。Linux sockaddr_un 的 sun_path 是 108 字节，pathname 还需终止 NUL。独立 authorizer 的旧默认地址也为 111 字节。

第二条链是原 PROCESS_CODEX_HOME_OVERRIDE 的 OnceLock。进程第一次设置后，另一个不同 home 返回 AlreadyExists；--test-threads=1 只串行执行，并不会重置全局 OnceLock。原两组三测试各放在同一个进程，故仅缩短目录仍不足。

原 wiremock 的请求期待值先于 host.start 注册，启动返回错误时，MockServer 的 Drop 验证可以覆盖原错误。已保存 stdout 只证明三个 Drop 断言 matched 0；它没有保存 Drop 之前的实际启动错误。本修订据具体源码消除两处障碍，不把未观测的 syscall 错误补成历史事实。

## 最小运行改变
新 SOURCE 为 source_cli6_v6，输出 cli6_v6，authority 位于 transport_cli6_v6/AUTH.cli6.json，均保持 create-only。短目录固定为 /home/qian-qi/.cache/n35c6-282018167c22-v1，由 runner 创建一次 0700，验证 real/effective UID 都为历史观测 UID 1000、GID 为当前 effective GID、规范路径且与原计量根同文件系统。不得预建、复用或在失败后自动清空该目录。

先完成两次原三名称 inventory；然后按原顺序，以完整名称和 --exact 分别启动六个原 Owner/lib-test 进程。每组三项仍共享 180 秒上限，两个 list 各 10 秒，所有操作另受原 540 秒工作/580 秒收尾/600 秒 H 总限。没有新 Cargo、没有 Rust 源写入、没有新的 CLI 构建。原 test crate、CLI 文件、请求期待值和断言均不改变。

原 CognitiveTestHost 在已编译测试进程内调用 run_app_server。固定 codex-cli 0.159.2 文件用于 Arg0DispatchPaths.codex_self_exe；本合同不把该调用关系写成“每次必启动外部 CLI app-server 进程”。

## 三个活动 socket 与计量
新 ctl/app 地址为 101 字节，authorizer 地址为 78 字节。允许的活动 socket 只可能是以下三个固定形状，临时随机分量严格来自已核 tempfile/fastrand 原源码：

- .tmp[A-Za-z0-9]{6}/agent/fleet/run/aaghu64s7r56mdd2v36p3hkrmcm.ctl
- .tmp[A-Za-z0-9]{6}/agent/fleet/run/aaghu64s7r56mdd2v36p3hkrmcm.app
- .tmp[A-Za-z0-9]{6}/cognitive-authority.sock

只有原非 strict 活动扫描且根标签恰为 cli_short_tmp 时才允许这些 S_ISSOCK 路径；UID 必须为实际 1000，nlink=1、size=0、规范路径，每次至多三个，完整 metadata 保存在 disk report。准入/收尾 strict 扫描禁止 socket。每个原进程前后及全阶段收尾还单独要求短目录为空，原 meter 增为 22 根而 active 计量包含这个第三根。runner 不 unlink/rmdir/rmtree 任何测试目录或 socket。

这不是对所有潜在 Unix socket 的放宽，也不是物理磁盘 metadata 零费用证明。原 size-by-path 20 GiB aggregate、12 GiB active、2 GiB free reserve 和 1 秒 cheap-free/10 秒 full-scan 机制保留；采样不原子、无全机 writer 排除、无独占空闲空间保证。

## 失败与真实身份
每个 Owner 保留完整 argv/stdin/stdout/stderr/receipt。原 kill/drain/wait/ECHILD/group-absence/EOF 及严格 receipt 比较未改。失败保留已观测 case 状态、首错、实际流与短目录残留，不跳过失败 case、不用空 filter、不重试已启动命令。实际 cases 即便已输出 PASS，后续 identity 或空目录检查失败仍使整个新阶段失败。

完整 compiler 97 路径 profile、2268 cache 文件、10494 源文件树、三个实际 lib-test、旧四 artifact backups、固定 CLI 和全部前件均按原门首末核验。历史 group_absent=false 与 cwd coverage incomplete 的范围不改变。是否新六项成功仅以真实 H、完整 RESULT、八个闭合 Owner 与全部首末门为准。

## Native26
Native26 的原 26 名称、finite-recursive-v1、三命令和源码 overlay 本包不运行。后续准入必须区分 unit29 的旧 v5 freeze 与本 CLI6 新 freeze，并核两 inventory 加六 exact 回执。新 CLI6 的实际 RESULT/H 槽仍为空，不能凭本源码填通过。

本包只做 immutable Git blobs 与全文读回，作者没有 H、host 写入、Cargo、模型、测试或 ref 操作。Root 是唯一发布、材料化、授权与实际调度者。
