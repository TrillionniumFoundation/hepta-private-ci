# Joint v2：完整 primal 的无损结构编码修复

状态：仅源码阅读、Node 字节/身份/逆差核验；未 AST、import Python、调用 LP/CDF、运行候选或 provider。唯一执行仍由 root 审阅后安排。

## 1. 实际失败与不变目标

原 v1 在首 prompt 的 `prior.encoded(report)` 触发 `ValueError("bounded tightening record")`，`completed_prompts=[]`。原 child receipt 为 `b4b652b80c6336b2f650b02a50ce08d6c62da69a`，失败原件保留在 b77ab245 系列归档。

实际加载的 `tighten_ttt_pairs.py` 是 `778abd4867393c4bffbf3934952fd71d4acfe523`；其 serializer 已使用 `sort_keys=True, separators=(",", ":")`，所以本修复不是删除缩进。旧失败只证明逻辑记录超过 64 KiB；旧包未保存完整首 prompt primal 或精确逻辑长度，不能声称已取得它们。

仍为同一固定候选、16 prompt、19 原 JSON 输入、448 树 LP（896 extrema）、原网格及一次全局尾项。概率、费用、策略系数、正算子、约束、完整 primal、历史同量交集和 verdict 规则均保持。没有新 CDF、actor、RNG、训练、native 或旧门重跑。

## 2. 固定结构与逐字可逆性

`joint_prompt_codec.py` 使用 `hepta.joint-primal.compact.v2`，只编码已知 joint prompt 审计结构。

- 每树重复键及固定 order 变成六项数组；解码恢复原字段和 order。
- lower/upper certificate 的 leaf/internal 全部 L/U/I、interior 位置、objective index 和 allocation SHA 保留。`[i,j]` 以 `128*j+i` 表示，按模 128 与整除反解；原位置小于 128、word index 小于 32768，故小于 `2^22`。
- 原规范非负十进制 exact word 仅在 JSON 更短时改为 `[scale, base64(numerator)]`；反解恢复原字符串，不转换浮点或截有效位。
- 其他所有字段原样保留，包括 old/new/proposed 区间、系数、身份与约束摘要。

wire envelope 保存逻辑规范 JSON 的 SHA256、字节数及编码记录。`pack` 返回前调用 `unpack`，要求展开后的规范 JSON 与原逻辑 JSON **逐字相同**。父子均沿原 validator 检查解码后的完整记录；编码成功不替代数学验收。

静态固定字段移除为每树 454 字节、28 树共 12,712 字节；interior 和 exact-word 还可缩短，envelope 有新增开销。未实际生成首 prompt，不能保证 wire 必定小于 64 KiB；超限仍失败，不删 primal。

## 3. 原上限和计时不变

| 对象 | v1 与 v2 相同限制 |
|---|---:|
| 每 prompt 写出的 wire | 64 KiB |
| 每 prompt 原逻辑 exact-word 字典 | 32 KiB |
| child 新计算 payload | 1 MiB |
| 新 TASK 完整保留输出/源码 | 2 MiB |
| 父 whole-phase | 60 秒 |
| child CPU soft/hard | 30 / 31 秒 |
| child RSS 观察验收 | 256 MiB |
| 进程组清理共享 deadline | 2 秒 |

`LOGICAL_LIMIT=256 KiB` 仅约束展开后已在内存中的逻辑记录，不另写文件，不放宽上述 wire/payload/TASK 限额。完整字典仍受原 32 KiB 限制。

wire 超限异常给出逻辑字节数、wire 字节数、字典字节数及逻辑 SHA；逻辑记录先超 256 KiB 仍是有界通用拒绝。成功 child receipt 同时记 wire identity 与 logical_bytes，wire 内含 logical_sha256。

RSS 是观察条件，不冒充 AS 或 cgroup 硬限制。父仍持有 `START+60` 权威 deadline；child 接剩余 duration，在自身 monotonic 起点重建局部 deadline。leader 退出后进程组检查、共享两秒清理和最后 publication deadline 均未改变。

## 4. 唯一源码差与身份

main 仅加 codec import，并把 `prior.encoded(report)` 改为 `encode_prompt(report)`；逆向两处精确恢复 `da858e44d490253aac21a280be34e4001faeae6f`。runner 仅改 TASK、pins/加载顺序、父子 decode、逻辑长度与 encoding scope；九块逆差恢复 `03dc2bef89c8fe4bdf2066a3cbfd216f0fa5a261`。stager 三块逆差恢复 `bfc715545522eb8d94cb609057c3df9ccfc5be97`。

| 新文件 | Git blob |
|---|---|
| joint_prompt_codec.py | `f29c2e430e176cd4f4e569cd19a935cfb34b2fd0` |
| tighten_joint_subtree.py | `7559396ed889d9b1fdbad3c9067ee1c0116f1084` |
| bounded_runner.py | `5c2b632b374f8b62ad173c1d2f3557ca53987547` |
| stage_sources.py | `e9d081c71c7e96ee850846087631e077c43e01b0` |
| manifest.json | `13adea632a98d914f4c625ac491eb3607f3a335b` |
| static_repair_diff.json | `239125fd52edd411c2c39f27f80a76c8a54736da` |

## 5. 固定 staging 与一次执行

新 TASK 为 `/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-joint-subtree-tightening-20261217-v2`，不能覆盖旧 v1。create-only stager 核四份 bundle 与 manifest，物化 12 源共 171,052 字节；19 原数学输入共 5,237,853 字节仍从原路径核验并独立记账。

四 bundle 字节数为 65,528 / 63,075 / 63,968 / 37,008，均不超过 65,536。第一份仅留 8 字节，须传原字节，不能加换行或改排版。

静态 prelaunch 上界 587,193 < 589,824 字节，余量 2,631；包括 incoming、manifest、stager、stage receipt 上界、物化源及运行快照等原记账对象。协议、独审 JSON 与 provider 外层日志须置 TASK 外。stage receipt 上界 4,135 字节，实际大小仍由原运行门核验。

root 审阅及正常预置后沿 `/usr/bin/python3 -I .../stage_sources.py` 和 `/usr/bin/python3 -I .../bounded_runner.py` 的原 CLI 执行，runner 显式身份参数及 snapshot 合同不变。禁止为凑体积隐藏预跑 LP 或手工 import 数学模块。只有新 v2 的一次受控执行；任何异常保留已产生原件，不自动重试或改输入/网格/参数/阈值/资源。

## 6. 证据范围

codec 全文独审 `8a6f092bc48f064211d4f1ce54f8afc98b8915fa`；旧 core 独审 `031781cf1306b64e176081b7340c3b1645fa62a0`、旧 runner 独审 `b23239aaae5f1454989d17924fa3f0ee31106886` 保留原范围。新接线/闭包另做窄审，不冒用旧审查。

已完成 Node 文件身份、bundle 解码、固定字段体积算术和源码逆差。Python AST、实际 codec round trip、LP、wire 是否 fit 和运行验收都尚未发生。原三次 inconclusive 与 joint v1 失败保留，v2 结论另存。
