# 自然四模态实验：Colab 私有输入运输 v2

这是已冻结自然四模态三臂实验的运行包装候选。它把现有 bank 接到实际安装的 `private-ml-cpu600-as16g-art96m-v1`，没有执行自然 pilot、训练或评估。正式入口还需要完成的 Colab Torch 资格、原件运输包身份、源码审阅和一次明确派发。

## 保持的科学定义

原 21 份科学源码仍按 182,756 B 的 SOURCE_ONLY_SNAPSHOT 固定，快照 SHA 为 `cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64`。四核心和 `run_worker.run` 不修改：827,123 个原参数，phase 臂增加 24 个 body 参数；固定与可训 phase 的初始 base/body 原字节一致。原 codec、heads、policy、feedback advance、四轮 proposal、实际 serialized 回报的严格 interval 接受规则以及先完成训练再读取 eval 的顺序均保留。

新入口直接调用该 `run` 函数，不调用旧 `main` 的 desktop 资源入口。旧 4 GiB cgroup 源文件保留原字节，作为明确的 fallback。新 `bounded_store.py` 是运输层子类，只收紧输出预算并如实记录当前预算，不改变生成、梯度、投影或接受阈值。

本次 pilot 仍只对 8 个 train context 做一次完整 soft forward/VJP、一次 clone/restore、8 棵实际生成树：0 次更新，0 次 eval 目标/embedding 解码，0 次 target-informed oracle。全 295 文件的哈希检查和复制发生在语义读取前；它会读取原始字节作身份核验，但不解码目标、向量或计算评价质量。训练输入的 split 筛选仍在冻结 `Bank.load` 内、任何该次语义目标读取之前。

## 资源合同与真实环境

v2 对应的 native contract SHA：

`5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625`

执行子进程的实际限制为 CPU soft/hard 550/560 s、地址空间 16 GiB、单文件 4 MiB、NOFILE 64、CORE 0、单 CPU affinity、nice 至少 15，外层 wall 600 s。这是 RLIMIT_AS 与进程资源限制，**不是 cgroup、物理 RAM 预留或聚合 CPU 配额**。native 允许已有更低的限制；包装核对回执与实际 `getrlimit` 一致且不超过合同，不擅自提高限制。科学阶段使用 576 s 协作期限；CPU soft signal 触发失败保全尝试，native hard limit 保持。

私有输入由 native 放在 `work` 的 sibling `inputs`，由实际环境变量与 before attestation 共同定位。源码经 native 限额设置后 `runpy.run_path` 执行。入口 SHA 与原生资源回执、运行 PID、Python executable、输入 task binding 一起核对。完整科学输出目录要求观察到至少 1 GiB 空闲空间；这不是存储预留保证。

构建器要求真实完成并独立通过的 Torch 资格记录提供：

```json
{
  "python": "实际精确版本",
  "packages": {"torch": "实际版本", "numpy": "实际版本", "scipy": "实际版本", "mpmath": "实际版本"},
  "module_entry_identities": {"四个包": {"bytes": "实际整数", "sha256": "实际入口文件 SHA"}},
  "qualification": {"artifact_sha256": "原 ZIP SHA", "audit_sha256": "独审回执 SHA", "passed": true}
}
```

当前候选限定将要独立资格的 Colab Python 3.13.18 与 CPU Torch 2.14.1+cpu。上述示意不是已完成的资格。每次实际导入前后核 metadata、`__version__` 与四个真实 `__file__` 入口 SHA；不把入口 SHA 声称为整个依赖包或全部 native 库重哈希。

## 私有 bank 的完整运输

`bank_archive.py` 只接受原 295 文件、2,766,359 B 的完整目录：

- BANK_MANIFEST SHA：`c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc`。
- 原 result SHA：`bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3`。
- 原 result 的 294 个文件描述再加 result 本身，必须无多余或缺失文件；原目录在打包前后完整核验。
- 新运输包为 ZIP_STORED、固定文件名、原件逐字节保持，单文件上界先算后写且低于 4 MiB。它是**新运输身份**，不冒称旧 E64 原 ZIP 的字节身份。

当前用户媒体公开授权仍未完成。运输包、真实私有输入声明、完整输出、embedding、逐 context 记录及权重只保留在授权私有存储与原 owned host；不会随源码公开。具体 license label 必须来自原来源/授权记录，由实际私有声明提供；构建器不推断或创造许可。host 上已完整核验的原 bank 与回执应继续保留，云复制不替代该原始保全。

## 从开始分卷的输出

`zip_volumes.py` 提供不可 seek 的 ZIP_STORED sink。每个写入块直接进入当前卷，任何卷都不超过 4 MiB；不会先写一个大 ZIP 再切分。使用固定 24 个卷名，未使用卷是确实存在的 0 B 文件，索引显式记录 empty placeholder 和空 SHA，不称作数据卷。

加上两个 native attestation、卷索引与运输状态，总共声明 28 件，低于 32 件上限；stdout/stderr 为 provider 保留名，另行完整保留。新预算为：

| 项目 | 上限或保留量 |
| --- | ---: |
| 实际 raw 科学原件 | 91.5 MiB |
| raw 内的结束/失败保全 reserve | 3 MiB |
| ZIP 头与 descriptor reserve | 2 MiB |
| 分卷 ZIP 总和 | 93.5 MiB |
| 两个原生 attestation | 各 64 KiB |
| 卷索引与运输状态 | 各 64 KiB |
| 规划中的两个 provider log reserve | 合计 2 MiB |
| 规划余量 | 256 KiB |
| 所有实际声明文件加完整原 log 总和 | 96 MiB |

[精确预算](STATIC_RESOURCE_ESTIMATE_V2.json) 已把 identity_before/checks、额外 helper 与更大的 ENTRY 纳入原 2 MiB metadata reserve：所列上限合计 1,884,160 B，尚余 212,992 B。原成功执行的保守 raw 静态上界仍为约 90.576489 MiB；扣除只在 finalization 写的文件后，nonfinal 上界约 88.013989 MiB，低于 88.5 MiB。失败 finalization 上界 2.6875 MiB，低于所留 3 MiB。当前最多 4,400 件成功文件，按 48 份源码的一般上限加 partial record 也只有 4,420 件，低于 4,500。不可 seek ZIP 加入每成员 16 B descriptor；最多 4,500 件、每名字至多 128 个 ASCII 字节，其头上界为 1,566,022 B，低于 2 MiB reserve。

2 MiB log reserve 是预算，不是截断许可；native 的每流上限另为 8 MiB。结束时及停止后的完整性 gate 使用实际完整日志大小。若日志增长使总和超限、出现缺卷或打包失败，保留同一 owned runtime 与原目录，不截断日志、不改声明、不以新 key 重跑，不先用会自动 release 的普通 collect。

包装在科学完成或异常后枚举**实际 raw 目录**，包括 Store 尚未登记的中断文件。目录枚举使用显式 onerror 回调；权限/I/O 错误必须向上抛出，不能静默略过子目录。正常失败也可形成完整前缀包。若 native hard kill 早于 finalization/打包，不能声称所有原件已收齐；原目录继续留在 owned runtime，必须先按固定任务身份检查并保全。

## 构建和收件接口

`build_cloud_candidate.py` 只读取原源码快照、实际资格 JSON 和私有输入声明。快照布局为根目录的 SOURCE_ONLY_SNAPSHOT.json 与 source/ 下 21 文件。它不打开声明指向的 bank，不导入 ML，不创建 process request。输出带 SHA 的单一 private600 入口、执行 config、28 名 artifact 声明及 build receipt；整个源码入口必须低于 262,144 B。训练模式还必须提供真实 pilot 封存的初始完整/基础参数 SHA；plain 的初始完整 SHA 对应基础参数前缀，两个 phase 臂对应相同完整 phase 初始 SHA。

`artifact_gate.py` 接收已经按原 native manifest 固定身份读回的私有文件、原 manifest、terminal 与 config。它核：

1. 同一终态身份、进程组已停止、完整 28 声明件与 2 条原 log，所有大小/SHA 与 native manifest 一致。
2. 两份 native 回执，尤其 parent 停止后写入的 input unchanged-after=true；运行中 before 回执不能代替它。
3. 24 卷顺序、大小与空占位，完整 ZIP SHA、每成员 CRC/原字节哈希、全部 raw 目录身份，以及 Store 完成文件索引的覆盖。
4. 最终实际总和不超过 100,663,296 B。完整失败前缀可通过**原件完整性** gate，但不会被说成科学成功或被授权继续训练。

只有该完整性 gate 通过后，操作层才可 ordinary collect，显式 `--max-bytes 100663296`，并按实际任务释放。gate 不负责获取 remote 原件、不修改资源，也不代替科学结果独审。

## 异常原文与身份保留

所有科学、后核、finalization、pack/describe 异常都把完整原始 traceback/message 输出到 provider stderr。摘要仍可截取，原日志不截取；ExceptionGroup 的默认宽度/深度省略也关闭。若原错误日志不能完整写出，hold 保持。

运行默认 `hold_runtime=true`。科学开始前保存 entry、全部实际 source、完整 295 bank 文件及实际导入环境的身份；科学成功或失败都再做完整后核。两次身份必须全部核验完成且逐项一致，才能解除 hold。枚举、权限、哈希、module entry 或任何后核失败都保留已观察到的前后记录，并保持同一 owned runtime；不能仅因输出 ZIP 与原输入 ZIP 完好而释放尚未保全的变更 source/bank 副本。

`identity_before.json` 保存科学前快照。`identity_checks.json` 保存完整前后身份及部分枚举观察，after 环境位于 `after.environment`。`natural-transport-status.json` 绑定该 proof 的原件 SHA。收件 gate 必须核 hold=false、完整错误捕获、封存 proof、完整前后相等、全部原 source/ENTRY 副本，以及固定 bank 全身份 `ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b`。

## 当前静态资格

`qualify_transport.py` 是 8 项标准库小文件资格；`qualify_cloud_v2.py` 现为 14 项合成集成检查，包括完整失败前缀、缺占位卷、单字节损坏和缺 after attestation 拒绝。另有 `qualify_retention.py` 的 8 项保全检查，覆盖 32,428 B 完整异常、宽/深 ExceptionGroup、四类 post 身份变化及不完整枚举。其环境、资格与 bank 标识均明确是假数据，只用于本地构建/解析；没有执行生成的入口、导入 ML、读取真实 bank 或派发科学任务。

第一次集成尝试发现本地源码快照实际位于 source/，构建器误用了快照根目录；该 FileNotFoundError 在打包前发生，修正目录接线后通过。后续交叉源审要求目录枚举错误显式上抛，已修正并加入合成故障用例。历史与最终源码身份分别保留，不能将修正后的通过描述为首次尝试通过。

根审修复前的 8/11 项原 stdout 和历史文件保持原样；最新回执为 evidence/ 下三个 RETENTION_V2 结尾的 JSON，修复记录见 RETENTION_FIX_HISTORY.json。后者是保全修复后的资格，不能与旧源码回执互换。
