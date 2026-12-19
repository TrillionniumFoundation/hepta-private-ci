# 固定传输 Python 标准库恢复窄静审

结论：本次固定源码与 PROCESS 范围未发现静态阻断。这里只认可供 ROOT 决定单次正常恢复的候选；未执行脚本、未创建环境、未调用 H，未证明新解释器能够启动或科学环境已经恢复。

## 固定原件与阅读范围

- 源码 f54aebf2b3d2418b2e29a579c92c664aa89292a0，全文 96 行、5,138 B，SHA256 28ebd50cbe85eb604cf6b93e2c4d7ff6a82ea353ddfb374cd5c0cccc7a0291d2。
- PROCESS 445d9ce86410b91cd528f584b64b230cc5dcad49，全文 22 行、5,886 B，SHA256 e86375346caa6bfaa0d54eb8f36dbeb4cfacfbf027c49168340503b122fec81b；stdin 与上述源码原字完全一致。
- 已发生的只读诊断 3815957a8b57c5927b07c108e4c25086410c8f3c，全文 1,721 B，SHA256 e79092d883d1bfb48dabf7d25f68bef7f0d66d27d694584e8fe5bd9cc8badf9b。原文显示两个 venv 均缺失，系统 Python 3.12.3 可读；这不是本恢复的执行结果。
- 三原件均由正常 Git 读取，独立按原 UTF-8 字节计算 Git blob、SHA256、长度；没有把大整数 stat 字段经浮点 JSON 重编码后充当原件。

## 实际操作和资源边界

恢复仅使用 /usr/bin/python3.12 的 -I -S -B -u 标准输入入口。系统二进制必须为 8,014,048 B 与固定 SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a；其与诊断相符。读取 regular 文件采用 O_NOFOLLOW/O_NONBLOCK，并核 fd 前后及路径 lstat 身份。

目标是原固定传输任务下缺失的 venv。TASKS 与 PARENT 必须为当前用户拥有的真实目录；目标 mkdir 为 create-only，已有目标即拒绝，不覆盖、删除或续写旧环境。失败保留已产生的新目录与错误摘要，未实施失败自动清理。

EnvBuilder 明确 with_pip=False、upgrade_deps=False、system_site_packages=False、clear=False、symlinks=False。已正常只读 CPython v3.12.3 官方 Lib/venv/__init__.py 的 create、setup_python、setup_scripts、post_setup 相关实现：该 Linux 默认路径复制解释器及激活文件；pip/升级所用子进程分支不由这些参数选择。官方原文：https://github.com/python/cpython/blob/v3.12.3/Lib/venv/__init__.py 。这项对照不证明主机发行版 venv 模块与官方文件逐字相同；候选只记录实际模块身份，没有预先钉其内容。

候选完整核三个复制二进制的字节数、SHA256 与执行位，并核空 site-packages、pyvenv.cfg 与目标目录 inode。三个二进制合计 24,042,144 B。唯一允许的符号链接为 lib64→lib；不读取模型、轮包或旧 partial。

PROCESS 固定 60 s、256 MiB、CPU100、nice5；脚本未 setrlimit 或修改 profile。50 s 是成功验收前的 elapsed 条件，不能称整脚本严格硬时限。64 entries 与 32 MiB 是创建后的验收门，不是创建期间的独立硬配额；最终 stdout/出版也不包含在该目录字节门中。

## 保留的结论限制

没有启动新解释器，interpreter_spawn_verified 与 group_absent_verified 保持 false。没有 fsync 承诺或掉电耐久性证明。标准库仍依赖该系统安装，不能把复制的二进制当作完整自含运行时。

previous_environment_restored、science_environment_restored 明确保留 false。V6 科学环境的包、模型模块、GPU/CPU 推理以及后续传输成功均未由本稿证明；两处 venv 缺失也不因此合并成同一恢复任务。

审阅仅涉及正常 Git 原字读取、静态控制流及自身文本哈希。0 候选执行、0 AST/import、0 H、0 tree/commit/ref 写入；本报告仅 create_blob 保全，不声称本地文件已落盘。
