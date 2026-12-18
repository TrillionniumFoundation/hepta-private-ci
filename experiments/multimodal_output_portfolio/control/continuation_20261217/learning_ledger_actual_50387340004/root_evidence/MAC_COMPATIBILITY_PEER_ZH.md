# Mac 固定原件接收器的 OS 兼容修复：独立静审

结论：PASS_STATIC_FIXED_DATA_ONLY；本次精确修订无静态阻断。尚未执行新接收器或验收器，不预测实际通过。

## 1. 精确绑定与实际阅读

- receiver：1586981003114d925c5c8ea3402468ecd9ca3378，94 行 / 5802 B，SHA256 faa98d9ca4cba5dd1e3fb68f400ba19bf215b4b63770b7dcdbf2956bd21055fa。
- verifier：5cc9f168661b9d67e784cc2da0b2e12ed55fed2e，190 行 / 14046 B，SHA256 8e5be97ee0f6b26a0c0795144e06114ee3de3d892716301fc0fb30a994117e5d。
- 精确差分：66e384efdf11dd749ff0d356bc5849c6fbec3cee。
- 前像：receiver 0ef94f0b0bef74a9ef867a457822cf446e124754；verifier 0e27736d275ea37ce0a9a3cbde4b484067c93421。
- 本人完整读两份最终源码；独立获取两前像原字并逐块正逆重放，receiver 5 块、verifier 3 块全部逐字恢复。
- 纯文本/哈希核对原件：112a52aa17b2a5f693695a0f5d2e564575da6a81。没有解析候选 Python AST 或导入候选。

## 2. 修复与资源范围

旧 receiver 的 RLIMIT_AS 调用实际位于 ROOT.mkdir 和 payload 读取之前；ROOT 报告的 job 1a28b6dd2c5-774e-6793 异常与该执行位置相容。本审未另取 H stderr，不冒称独立复现 OS 异常或旧进程终态。
两新源码均只允许 sys.platform == darwin，移除本次无法设置的 RLIMIT_AS；报告明确 address_space_limit_enforced=false、无 OS 物理内存硬界，并保存旧失败 job 身份。
receiver 的 alarm 60 秒、CPU 10/12 秒、FSIZE 64 MiB、CORE 0 原值不变；verifier 的 alarm 30 秒、CPU 10/12 秒、FSIZE 8 MiB、CORE 0 原值不变。
ZIP 上限严格收紧为 1024 个 central-directory 条目、总解压声明长度 16 MiB、每件 8 MiB。未增加科学任务资源，也未改变原工程测试身份、重跑策略或任何模型参数。
此为不同 OS 下的明确数据读取合同，不声称仍有原先请求的 256 MiB 地址空间限制。其它 setrlimit 若也不被该环境接受，会继续拒绝，不悄悄放宽。
alarm/FSIZE/CPU 或外层硬结束可使最终 JSON 缺失；不能把源码中的 finally 当成强杀后一定可发布回执的保证。

## 3. 同一已收 ZIP 与失败保全

唯一输入为既有 /private/tmp/hepta-ndu-ledger-reception-oaa95tep/artifact.zip；请求只收 source_zip/source_version。
严格匹配原路径、无 symlink 的规范路径和完整五字段 version：
16777232:754867339:2280878:1797635314311977934:1797635314314033358。
用 O_RDONLY | O_NOFOLLOW 打开，fstat 验 regular file 与原 version，最多读取 EXPECTED_SIZE+1，并再次 fstat；固定 2280878 B 与 SHA256 f4f13b97cb2624e74b8d1fe46b6008a12bec60970423ad4382c743c190da91d2 不变。
未加入 HTTP 请求、Range、重下载或其它路由；原 urllib import 不构成请求，实际 body 只读取上述本地 descriptor。
目的目录 exist_ok=false，原 ZIP 复制和各文件使用 xb；不覆盖既有成功原件。路径穿越、绝对路径、反斜杠、NUL、symlink 成员、重复名字、加密成员和过大条目拒绝。
全部文件通过完整解压长度与 CRC 后记录 bytes/SHA256/Git identity；普通异常保留已写前缀和失败报告，不把部分接收标为成功。

## 4. 验收器范围与未完成项

verifier 保留同 ZIP 全字身份、接收成员身份与总量、542 项清单和 548 文件完整集合、外层 metadata hash/event/source/attempt、64 原源针及工程源针。
原命令/日志/进程组、Git tree/NUL 差分、三阶段原 argv/预算、五个 snapshot、fix/fmt 原像后像、全部 JUnit 与必要叶逐项检查主体不变。
固定源为 4989800740e6e2935a5f4c2c3973fa960e23717c；本审不把接收器自报 passed 当作实际工程验收，也不把测试前通过套到后处理源。postprocessed_content_tested=false 保留。
边界为 ROOT 所有的固定下载原件及接收目录；这些哈希核对不额外建立外部签名、owner 权限或只读 lease。源码没有运行工程命令、SMT、VM、native kernel、模型或 RNG。
本轮仅 Git 原字读取/保全与纯字符串、JSON 和哈希核验；HTTP/H/ref/候选执行均为零。实际数据接收由 ROOT 另行唯一派发，旧 failed 历史保持。
