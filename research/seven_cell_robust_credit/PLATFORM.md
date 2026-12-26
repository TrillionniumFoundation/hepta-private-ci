# 保留完整确认的受控 Agentd 计时复核

[测试前方案](PLATFORM_PLAN.md) · [前两轮结果](INTENT_LOAD.md) · [为什么测平台查询](INTENT_PROBE.md) · [变更源](../../codex-rs/login/src/auth/default_client.rs) · [逐批比较与核对](platform_compare.json)

**在本机单逻辑 CPU 亲和性和 0.25 CPU 配额条件下，目标 18 批全部在四秒内交付。** 每批 16 项，含进程启动、初始登记、公用首项执行、逐次独立线程、Observer 确认、账本读回、终止和整批结果可用。最慢 2.7602 秒。默认调度额外 6 批也按时。验证的工作是[受控语句签收](INTENT.md)。它不能给出真实模型推理、并发外部工具或其他工程压力测试的结论。

## 什么发生了变化

`get_codex_user_agent` 计算机器平台信息时会调用 `os_info::get()`，在这套 Linux 环境中系统信息库可运行子进程。进程内用 `OnceLock` 保存该次平台观察。进程退出时清除，运行期间若操作系统升级需要重启才能看到新版。未保存请求、认证信息、用户结果或完整 User-Agent。调用端、后缀和合法性处理每次重新计算。受控服务仍在每个请求检查所有者、建立新连接和线程并取得独立操作许可。

测试源、输入、判据、编译选项、机器和开发版 CLI 与[单核对照](intent_strict_affinity.json)相同。用原[计时器](intent_load.py)测首轮，再用[反序和新增负载脚本](intent_platform.py)测后续。后六批各取两个语料次序 48 至 95 的位置（从零开始），每批新旧程序都运行，前后次序交替。

| 条件 | 及时批次 | 批次墙钟最短 / 中位 / 最长，秒 | 子进程 CPU 中位，秒 | 整组正确 |
|---|---:|---|---:|---:|
| 旧版单核，原六批 | 5/6 | 3.777 / 3.804 / 4.122 | 0.932 | 75/96 |
| [新版单核，原六批](platform_strict_pin.json) | 6/6 | 2.619 / 2.699 / 2.710 | 0.648 | 75/96 |
| [新版单核，反序](platform_confirm.json) | 6/6 | 2.615 / 2.691 / 2.760 | 0.643 | 75/96 |
| 旧版单核，新增六批 | 6/6 | 3.796 / 3.891 / 3.974 | 0.943 | 61/96 |
| 新版单核，新增六批 | 6/6 | 2.613 / 2.678 / 2.727 | 0.638 | 61/96 |
| [新版默认调度，原六批](platform_strict_default.json) | 6/6 | 3.507 / 3.744 / 3.816 | 0.899 | 75/96 |
| [常规资源新版单核](platform_standard_pin.json) | 6/6 | 0.700 / 0.727 / 0.738 | 0.612 | 75/96 |
| [常规资源新版默认](platform_standard_default.json) | 6/6 | 0.625 / 0.633 / 0.659 | 0.646 | 75/96 |

交替运行的新增六批，旧程序也全部按时。新版逐对墙钟比值（旧除以新）范围 1.392 至 1.516，中位 1.456。原六批两轮运行环境可能随时间变化，交替的新六批作为另一个比较。所有受限组都实际读到每 100 毫秒 25 毫秒、内存 2 GiB、零交换及 256 任务。程序报告的通过数按原纳秒读数计算。首次及反序是同一批输入重复，独立任务数上限 192。任务数不足以给出生产失败率上界，正常范围下固定单核又会使墙钟变慢。

## 实际签收与冷读

同一版程序另用[研究宿主](intent_host.py)从新目录重做 405 笔 B 和 3,027 笔 C、两次选择、两次保持及下一进程冷读。整次监督命令用时 65.394 秒。与原来[汇总](intent_live.json)逐字节一致，SHA256 为 `97630cb84bcb197bf7c95f2050d46fc168517fcf7f5adc422acdea5e183cfc39`。覆盖 144 个批次和 3,432 笔任务，另有每批一次公用登记。原程序检查每笔账本确认，汇总只保留规范输入、答题、次序和分数等记录。本次没有声称新建账本本身的时间戳与身份也逐字节相同。

## 重算

先按[签收实验](INTENT.md)准备原输入。使用[相同编译与计时命令](INTENT_LOAD.md)，保留改动前后的测试程序 `OLD` 和 `NEWBIN`。令 `CLIENT` 为本次变更的 Rust 路径。`FIRST` 是同一单核条件下新得到的首轮报告，`OUT` 是尚未存在的路径。脚本检查多次调用的输入、选中版本、初始条件和所有回执。归档读回可直接用最后一行重新计算。

```bash
first=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
lock=$(sha256sum "$FIRST" | cut -d' ' -f1)
systemd-run --user --scope --quiet -p CPUQuota=25% -p MemoryMax=2147483648 \
  -p MemorySwapMax=0 -p TasksMax=256 -- taskset --cpu-list "$first" \
  /usr/bin/python3 -B -S intent_platform.py "$OLD" "$NEWBIN" "$SRC" "$CLIENT" "$PANEL" "$FIRST" "$lock" "$OUT"
python3 -B -S platform_compare.py "$PANEL" | cmp - platform_compare.json
```

程序核对的是本次已记录的二进制标识。其他机器或工具链的构建可有不同标识，需为新试验单独登记，不能直接将新程序声称为相同构建。

## 回归检查

用相同客户端源运行开发配置的 `just test -p codex-login --locked`，195 项通过，零跳过，121.648 秒。运行 `just test -p codex-hepta-agentd --locked`，345 项通过，6 项跳过，196.945 秒。两条命令都以 0 退出。使用离线依赖、4 个构建任务与 2 个 nextest 测试线程。跳过的测试未计入通过。全工作副本的 `just fmt` 因既有 BUILD.bazel 差异需要 dotslash 而失败。另按本次提交的唯一 Rust 差异和仓库格式脚本、工具配置在干净的范围内重跑 `just fmt` 和 `just fmt --check`，均成功。格式化后客户端 SHA256 仍为 `adbe8ed941cd1d924df95458c3e124c18c91d8cbb9db72c995ee08d2a37deb51`。未据此宣称整个仓库的格式均已核对。
