# 首次真实 Windows job：准备阶段失败

run 53270144638 / job 164968614515 / attempt 1；源码 ae3c33d6757e115062c6fdccddef3f37efc34c3b。
这是 pull_request 首次真实 job，不是先前的配置拒绝 run53269770348。
checkout、setup-bazel-ci、setup-python 均成功；实验 runner 在工具文件哈希阶段失败。
Get-Command python -CommandType Application 的 .Source 返回两个路径数组。
正确首项为工具缓存 Python3.12.10；第二项是 WindowsApps/python.exe，Get-FileHash 对它抛出原 IOException。
bazel 同样解析为四项数组，尚未进入版本命令。
原 RUN.json 为 commands=[]、test_command_attempted=false、exit_code=1；计数器按冻结协议拒绝无目标命令。
本次 runner 的 fresh setup / initial probe / Bazel version / 原 Rust 用例均为 0。
前面的 setup-bazel-ci 已执行其常规配置，不能把上述计数误称整台 Windows 从未运行任何 setup。

33 项 INPUTS_BEFORE/AFTER 逐条匹配冻结锁，两份原 8163B 文件字节完全相同。
原始 ZIP 为 8299B，SHA256 de9f05e7c0130e09399529251319f07e87257a47c0a91cd1275b8ffd89ee253f。
完整 job log 按 GitHub 工具返回的 UTF8/CRLF 字节保全：147022B；XZ 无损压缩。
ZIP 内 5 成员的路径/大小/SHA 见 MANIFEST.json；原 ZIP 与日志均作为真正二进制 Git blob 保存。
没有生成 setup、initial、final 或 test stdout 的伪原件。

根代理授权的最小后续候选：Get-Command 显式 Select-Object -First 1 后读取 scalar.Source，并验证非空字符串。
按实际解析顺序只取首项，不搜索跳过失败项；保留 Python3.12、Bazel9.2 与所有权限校验。
此证据阶段不 rerun、不移动 ref，也不宣称 SQLite 行为或继承假说已被测试。
