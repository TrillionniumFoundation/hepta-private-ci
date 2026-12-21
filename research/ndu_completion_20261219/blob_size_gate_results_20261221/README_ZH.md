# 固定研究提交的原 blob-size 门禁结果

原脚本在固定 BASE `a7c6c37848ffaddba8f4addd808c4a97945b3975`、HEAD `6bbb200946fc62dc32f817dbdbb80099738ac5ca` 上检查 **2,607 个 changed files，真实 exit 0，65.942611463 秒**。本结果只闭合这个固定范围的本地大小门禁，不代表 GitHub workflow 或当前 main 的 required checks 通过。

## 两次实际执行与中间对象准备

| 执行 | 实际结果 | 墙钟 | 范围 |
|---|---:|---:|---|
| 原始首次执行 | timeout，exit −15 | 600.017550449 秒 | 原脚本、512,000 字节限制、原 allowlist |
| 有界本地对象准备 | exit 0 | 3.559074842 秒 | 187 个确切缺失 blob，无 fetch |
| 对象准备后的唯一原门禁执行 | exit 0，未超时 | 65.942611463 秒 | 同脚本、同范围、同限制、同 allowlist，禁网/lazy fetch |

首次超时及其零字节 stdout/stderr 原件完整保留，没有被成功执行覆盖。原脚本先收集全部路径的大小/二进制属性，再打印报告，所以零日志不能定位历史上具体哪条 Git 子命令阻塞，不能据此推断服务额度或网络故障。

受限本地检查确认仓库使用 blob:none partial clone；固定范围需要 2,437 个唯一 blob，当时 187 个缺失，涉及 188 个 HEAD 路径，BASE 必要 blob 无缺失。当前首个缺失对象的禁网 cat-file 实际 exit 128，确立可复查的对象前置条件。

全部缺失对象都有已知本地来源：184 个对象使用原工作区字节，另外三个 CSV 只在内存将 CRLF 转为 LF，结果逐项精确匹配固定 HEAD 的 Git blob 标识。写入前全部源大小/SHA与目标标识通过，总 canonical payload 2,054,258 字节；187 次写入后 2,437 个必要 blob 均可本地读取。index 与工作区字节未改，没有全仓 hydrate 或下载其它 refs。

## 原规则及实际分类

原 [check_blob_size.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bbb200946fc62dc32f817dbdbb80099738ac5ca/scripts/check_blob_size.py) 为 5,340 字节，SHA `a6a66ffc6c1fe7f52092c96e746725de38a7ea8a2bb4d7fd7f4c825b778c14c9`；实际 [allowlist](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bbb200946fc62dc32f817dbdbb80099738ac5ca/.github/blob-size-allowlist.txt) 为 4,278 字节，SHA `363f7e0e477b2330a7587dcdb9ecdaff9b648f2fba3250d3872f8d803c829e9b`。两次门禁读取首末身份相同；本次恢复没有放宽规则或新增 allowlist 项。

| 原脚本分类 | 文件数 |
|---|---:|
| non-binary, ok | 2,496 |
| binary, ok | 99 |
| non-binary, allowlisted | 7 |
| binary, allowlisted | 5 |

`stdout.log` 保留原字节，369,519 字节、2,608 行，SHA `5f757088c6ebea0ba5fcb8ca85bf852d89ea52c143c036f375ec0e2640a40edc`。`stderr.log` 为零字节。真实 Popen.wait 与外层工具均退出0。`ACTUAL_EXITS.json` 仅将机器私有路径改为命令相对路径并省略临时 PID，退出、时间、源身份及原回执 SHA 均保留。

## 另行修复的 CSV 公开字节清单

固定6bbb提交的三个 gap CSV 使用 LF，但同一提交的公开清单声明本地 CRLF 原件身份。表格数字相同仍不等于字节清单匹配。原差异记录在 `ORIGINAL_FIXED_HEAD_CSV_MISMATCH.json`，没有被缓存准备掩盖。

root 随后通过 base64 Git blob 保持原 CRLF，发布 [209139ab376fc95bd1ce7f3871322ba553bdedae](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/209139ab376fc95bd1ce7f3871322ba553bdedae)，并按 base64 实际读回全部10个payload和公开清单，共11文件，Git blob与内容均匹配原清单/本地字节。`GAP_REPAIR_READBACK_SUMMARY.json` 保留该读取摘要及原回执身份。该修复没有重新运行任何科学计算；本门禁仍明确固定在6bbb，不把后续提交冒充已执行范围。

## 证据范围

本目录是封闭原件的投影。完整原始审阅、对象准备及新门禁清单分别原字节保留为 `REVIEW_RAW_MANIFEST.json`、`PREPARATION_RAW_MANIFEST.json`、`RUN_RAW_MANIFEST.json`。projector核对全部输入文件的完整集合、大小及SHA，并在输出后再次复核；没有运行Git门禁、模型、训练或评分。`PUBLIC_MANIFEST.json`只列实际payload，不将自身伪装为零字节成员。
