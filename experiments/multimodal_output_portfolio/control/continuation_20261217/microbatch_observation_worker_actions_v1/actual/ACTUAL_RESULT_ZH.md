# Worker-host 实际 CI：150 项通过，后处理冷检查超时

固定源码 `c911cf56783ae461e2ec4093f47adedd97829958`（tree `586e42cf07337bc51c2e6673ab13a70e61a28ea2`），工程事件 `ecec61a30f74bc34d64e4662b3aaa673f6f5ce48`，正常 Actions run `50479132867` / job `155757190587` 已结束。总 gate 是失败，不能记为通过。

## 已经取得的结果

| 阶段 | 正常结果 | 实际 elapsed 秒 |
|---|---|---:|
| 固定源码 CLI build | exit 0；实际二进制在测试前后身份相同 | 1348.5328106880188 |
| whole codex-hepta-infer-worker-host / 原 just test | exit 0；JUnit 150 项全部通过、0 skipped | 931.4345502853394 |
| 原 just fix -p codex-hepta-infer-worker-host | 600 秒冷 clippy 上限触发，exit 143，进程组确认退出 | 600.0568926334381 |
| 原 just fmt --base | 未开始 | null |

JUnit 的 150 项来自 unit 141、worker CLI 4、final-use process 1、crash matrix 4。原 13 个 required tests 全部有唯一通过记录，包括三项新增失败 observation 保留回归及真实 agentd worker fixture。原 nextest retry policy 保留；这些是观察到的最终 testcases，不额外宣称所有历史 attempt 均成功。

fix 的 stderr 最后仍在 Checking 项目依赖，结束原因为 supervisor SIGTERM。记录没有已完成的 lint 结论；不能把 timeout 改写为 Rust 测试或参数修复失败。最后 worktree 干净，测试前后固定源码不变，没有产生待应用 patch。当前真实缺口是该固定源码的完整 lint 与格式 gate。

## 原件与独立接收

Actions artifact `17309402852` 的完整 ZIP 已永久收入本目录：7,088,019 B，SHA256 `e13a3b8cc3765498d8ab66b6661714eaa67fbe65ab438807b1f1190271396fce`；1,789 个成员，展开 29,323,609 B。ROOT 已核全部 ZIP CRC，并对内部 manifest 的 1,783 件逐项核 bytes、SHA256 和 Git blob SHA；JUnit XML 另外读回确认 150 / 0 failure / 0 skipped。

执行 receipt 保存原 source、四次全量阶段快照、完整日志、JUnit、实际工具及二进制身份。原 gate wall 2890.113145569 秒，记录 self 加已回收子进程 CPU 2301.250331 秒；子进程最大 RSS 6,469,296,128 B。各峰值不能相加，未声称给物理内存或全进程树 CPU 施加统一限额。

ROOT 第一次接收核脚本错误地把 Git blob framing 的 NUL 写为两个字面字符，导致对第一件的 Git SHA 断言失败。修正为 bytes([0]) 后全部通过；前后源码与失败输出一并保留。这一错误属于接收核脚本，没有修改 ZIP 或原 CI 结果。

## 后续闭合路径

同一固定 c911 源的 test 和二进制结果已取得；下一正常工程增量单独完成原 lint/fmt 命令，明确针对冷检查设置新有界时间窗，保留前后完整源身份。若后处理未改源码，可按相同固定源合并证据；如生成任何内容变化，必须审阅该 patch 并对新字节重新验证，不能继承旧 150 项结果。新菜单大小修复尚属另一个源码版本，亦不能借本 run 通过。
