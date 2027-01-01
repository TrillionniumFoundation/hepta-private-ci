# Native88 V2：Root 审阅与六个实际文件控制

用户日期：2026-12-30。原始机器时间保留在原件，不据此宣称持续研究已满20小时。

## 实际结果

Root 已完整读取 V1→V2 owner/workflow diff、V2 协议、固定控制请求和控制源码。43 个准备文件、476305 B 的本地字节全部与未引用 Git tree `38196cc7c3592ab0c9d7285bc44c8e0272f8b878` 对应 blob 相同。24 个 owning source 中23个不变，包含全部16个科学源；原通用 `read` AST 一致，仍使用 `O_NOFOLLOW`。

`qualification/test_os_release_v2.py` 已由唯一 Root 控制入口执行一次。六个真实文件场景全部符合预先固定的预言：普通文件、相对 vendor 链接、绝对 vendor 链接均返回29 B；其他链接、vendor 二次跳转、真实读取后替换 inode 均按指定错误拒绝。相对链接场景还实际重现旧 generic read 的一次 ELOOP。没有运行 owner main、供应器、模型、旧 CI 或旧科学控制。

实际 helper 6 attempted、3 returned、3指定拒绝；旧 generic read 1 attempted、1 ELOOP；文件描述符4→4。子进程正常退出0，`wait4` 已取得原终态，无 timeout、kill、截断或 UNKNOWN。控制、owner、owned helper 三份源及实际 Python 可执行文件前后身份相同。

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| `qualification/actual_v2/CONTROLS_V2.json` | 8682 | d01b9ba708977033954eeada28863d09c40efc905a51e16b2f40399e53b8891a |
| `qualification/outer_actual_v2/stdout.txt` | 8682 | d01b9ba708977033954eeada28863d09c40efc905a51e16b2f40399e53b8891a |
| `qualification/outer_actual_v2/stderr.txt` | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| `qualification/outer_actual_v2/ROOT_CONTROL_TERMINAL_V2.json` | 2892 | 30505acbbc6c1fe98c2365de3f9c6e78d999bfc3053b75e5d24fc0cff3ce9740 |

完整被等待的子进程 CPU 0.247697 s（user 0.182294、system 0.065403），最大 RSS 29964 KiB，外层观察 lifetime 0.26632522999898356 s。四份原件共20256 B。内层 cost_before_output 不覆盖最终编码和写入，完整子进程成本使用外层 wait4。Root 父进程前缀成本另存，没有当成整个 ChatGPT 或 GitHub 工作流成本。

## 修复与实际模型运行

旧 V1 run 53119762639 的首个 `/etc/os-release` 读取失败原件保持原样。旧记录没有 readlink，不能倒填具体链接目标。V2 对固定系统入口单独允许规定 vendor 链接，并记录实际 lstat/readlink/resolve；[systemd 官方说明](https://www.freedesktop.org/software/systemd/man/latest/os-release.html) 允许这种系统布局。本修复限于可信稳定的 runner 系统目录。

上述控制通过后，Root 可把 ADMISSION.json 绑定新鲜父提交，以新 V2 workflow 启动一次实际运行。科学源、软件锁、52个供应对象、88 forward / 1136 positions 及原各阶段上限保持原样。模型成功与否须来自新的 run 和完整原件。

SOURCE_STATUS_V2.json、SOURCE_ONLY_STATIC_RECORD_V2.json 和协议正文记录原准备阶段。review_basis 下 PREPARED_V2 文件保留 Root 改写 admission/workflow/manifest 前的字节；当前状态以 ADMISSION.json、本报告和后续实际 run 回执为准。
