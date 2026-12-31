# 42ca 两组件原始执行：七项 Rust 通过，编排验收失败

原运行 [52898434824](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52898434824)、job 163767088104、attempt 1 于 2026-12-31 04:30:55 UTC 结束，GitHub 总状态为 failure。它始终测试固定 `3a173352f87f8c5bde268c4adddf4d8c456e1ac0`（tree `8b2fc8c44d1fe161b3472f8475dee3c183733fb6`，直接父 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c`）。没有重启、重跑或把后验解释改写进原记录。

## 实际执行

| 阶段 | 真实结果 | 完整原日志 |
| --- | --- | --- |
| Python 编排控制 | 8 passed，0.274455640 s；不是 Rust 或模型工作 | 4464 B，SHA256 a50704b3f2b25a308793064bf2f010fcc35fbb7a3ccdb224b33a7854bb8ed584 |
| observed-turn client | 4 tests run，4 passed，27 filtered/skipped；测试 0.194 s，整个命令 495.615789076 s | 114046 B，SHA256 c0f9c38f4c897cfcbc6187cc695d362f496ab5ff9a87f07817743ad177d32763 |
| 同源 CLI build | cargo build exit 0；0 tests；344.554913141 s | 56025 B，SHA256 850f656a7bd3774f13dbcb979e5a36b130979b9f70cb737e7e0fd84dfb2af235 |
| native adoption | 3 tests run，3 passed (3 slow)，15 filtered/skipped；测试 94.046 s，整个命令 325.425497288 s | 58891 B，SHA256 08084a1585372208133e7c2a6bbe650ab49b2a7dbc8ba65839e14937d2c47ffc |

测试调用严格使用原固定 `just test` 参数；完整 argv、原前后源码及锁文件身份均在 raw/ 各阶段 JSON。客户端 nextest ID 为 `5c1f0430-4b46-4c6f-b3ee-d2172509ea97`，采用测试 ID 为 `c0244010-7b67-47ca-8dae-ec6f0c2ee6ef`。七个完整 PASS 名称逐个保留在原日志，没有失败或实际重试。

同源 CLI 原 ELF 为 563576608 B，SHA256 `5227a3ea2903418f6ca91560ff7cb58ff42c811c05a99a37b5ad831a70961f6f`。CLI_BINARY 与 CLI_AFTER_ADOPTION 的 path/device/inode/mtime/bytes/hash 完全一致。本归档保留真实身份收据，未归档 563 MB ELF 正文，也不将它视为可跨主机直接重用的执行产物。

## 确定的编排缺陷

新命名验收器只允许无 slow 注记的 Summary，因此拒绝官方原行：

`Summary [  94.046s] 3 tests run: 3 passed (3 slow), 15 skipped`

原完整日志还包含各 case 的 `TRY 1 SLOW [> 30.000s]`，随后为对应唯一 PASS，实际历时 31.803 / 30.957 / 31.282 s。这是第一次尝试的进度提示，不是第二次执行。仅修 Summary 后，旧泛 TRY 拒绝规则仍会误拒这些行；后继解析应识别准确的官方 first-attempt slow 结构，继续拒绝 TRY 2、失败、flaky、重复/无关 PASS 和错误身份。该缺陷属于本次新增编排器，不是生产代码断言失败。

原 `03-adoption-next-request.cases.json` 的 passed=false、ADMISSIONS 的 adoption=false 和 SUMMARY 的 failed_or_incomplete 原封不动。fix/fmt 没有启动；POSTPROCESS.patch 为零字节；source HEAD、tree、locks 与 clean 状态保持。后验解析修复及任何另行后处理必须独立记录，不能把此原工作流改记为 success。

## 原件保全

GitHub artifact 18303472365 的原 ZIP 为 49861 B，SHA256 `62c5ac47b7b76a553808ad29f87d7fc2d46139efc1d99fb13e24bf28b76615de`，与 GitHub metadata/upload log 一致。全部 23 个成员实际解码、CRC 核对、字节数及 SHA256 核对通过；完整成员表在 ZIP_READBACK.json。raw/ 保存原成员字节，ORIGINAL_ARTIFACT.zip 保存原压缩包，ORIGINAL_JOB.log 保存 API 取得的完整 job 文本。包中没有 JUnit，不补造 XML。

本次仅两个命名组件资格。旧完整七阶段门、CI11 五个已知 MCP 失败以及 3c3/后继 external/adoption 源码的未执行边界均未改写。滤掉的其他测试不计入本次七项，也不声称完整系统通过。
