# Chain 全特性 Linux 构建与十四项原生功能回读

[已验证] 限定于 0992ec708fa08ade6a2128e21262f88a0f714e35，Git 树 538f5baf08762f5d5a1ca34b44334ee6a2001b1b。开发配置禁用生产。工作区有 26 个包，索引 41,914 项，物化的 5,692 个非 evidence 路径已按字节复核。其余 36,222 项仅按索引绑定。原机 Rust 1.95.0、OpenSSL 3.5.9。该次初始调度的外层状态为 effect_unknown 125，不能把它写成成功的 CI。其后独立读取三份实际 Cargo 完成记录和产物的进程退出 0。全特性离线锁定的 check、build、test --no-run 分别有 504、37、503 条工作区产物记录。389 个真实 Linux 测试可执行文件共 2,780,842,496 字节，原机两次读取的清单摘要均为 ded246c8fafb90e3643821f226df4295a797ed91d31389dc5d14a03fe168bada。

[已验证] 两个互斥组共调用 30 次程序，其中 16 次列目录，14 次各执行一个准确用例，包含一项手动选中的忽略用例。core 的五项含开发 CLI 历史、锚定冷开和轮换、奖励到期后的历史回放、跨库帧互通、模型文件实读。more 的九项含账户、根、六用途合并及六个单独帧。普通 CLI 读回和带锚历史是不同路径。重放没有产生新的原生样本。

## 复算

运行 `sha256sum -c SHA256SUMS` 和 `python3 -IBO replay.py`。程序在临时目录逐字恢复 calls.json 内 34 份文本记录，其中包含 30 次输出、两份运行表和两份完成回执。两种 Python 模式均检查实跑参数、目标三元组、程序哈希、原生测试名与退出状态。physical.json 是原机的索引、阶段和可执行文件投影。完整 Cargo JSONL、编译目录及二进制留在原机，离线重放只能核其绑定。

保有原机目录时可用 `python3 -IBO physical.py --finished /path/to/pinned91 --check physical.json` 重读产物。若要重新实跑，可以使用 `python3 -IBO cases.py --finished /path/to/pinned91 --physical physical.json --group core --run /path/to/new-core`，more 需要另一个新目录。目录应当位于构建树外。已有 ELF 和 CLI 路径是本次运行的一部分，换目录或重新编译须单列新记录。

[已验证] compare96.py 独立核对主线 660e56dd 与后续开发候选 8115db44 的历史清单。使用 `python3 -IBO compare96.py --repo /path/to/chain --check compare.json`，仓库需有两提交树和清单原件。2,613 个固定路径均在，主线已有 208 项证据对象不同，候选另有 33 个对象变化。这与 PoN 的 23 项登记检查范围不同。未改写历史清单。

[未解决 / 纯概念] 仍缺同一交付树的跨平台 CI、全套用例、19 种用途的完整联合迁移和独立回滚验证。不能把本次 14 项、后续版本、早期全套运行或其他机器结果相加成为生产验收。单机结果不证明密码强度。
