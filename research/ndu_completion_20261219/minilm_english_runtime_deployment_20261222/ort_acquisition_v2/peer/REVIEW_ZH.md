# ORT 单件前缀下载后继：独立源码窄审

## 结论与范围

审阅对象为 DELIVERY_INDEX `c50b9b7efcf9d11bddf8c94822df2e5ff26de1ff`、核心 `f483dd4b88450316616aa331ea211dbb9e1dba83`。在本次限定源码、实际旧原件接合及静态预算核对范围内，未发现新的确定正常路径阻断，不要求修改已冻结源码。这不是下载成功、安装成功或数值运行时准入。

完整读取两份新 Python；核对 BIO 与 support 的全部父差分，复核原 Owner 的调用参数、返回及关闭接口。旧实际 RESULT 的全文字节身份已核，但语义复核限于本次准入所需的失败、源、收据和前缀字段。没有读取宿主前缀、发网络请求或运行候选；没有 H、模型、宿主写入或 ref 变更。

## 1. 固定来源与保留旧失败

`run_ort_acquire.py:126–186` 仅消费原 publication `0638a45be5cfe2b985433c5481b1390ce74d0a15` 的指定 H1、7 个输出成员、原 11 源与 freeze、未接受的前缀。原 H 为 `1a2b229feb6-d253-2f274`；原 Owner 为 -9 / absolute_deadline。新代码要求原 wait、ECHILD、group absence、双 EOF、subreaper restored，且原失败状态、0安装/前向含义不被改成成功。

独立核同：原 RESULT 内 receipt 与原独立 receipt 全等；source_before/source_after 与 legacy.files 全等；freeze、manifest、job 和前缀身份与 AUTH 模板吻合。21 个只读对象来自 8 个输出（包含 MF）、12 个源（包含 freeze）及 1 个前缀。原前缀为 1,572,864 B / `af7b18139927f60e85df864632b27b73b5543438adf9d2ec4f8d671c93698805`，必须保持原 stamp；发生变化直接拒绝。

## 2. 一次 HTTP 与两种完整拼接

`ort_response.py:34–80,96–172` 固定原 job URL 与输出位置；使用默认校验 TLS、禁止代理、禁止重定向；一次 GET，Range 从 1,572,864 开始，无 retry。

- 206 仅接受 `bytes 1572864-17097530/17097531`，先写新复制的完整前缀，再写 15,524,667 字节。
- 200 必须没有 Content-Range，从新空目标写 17,097,531 字节；不把已复制前缀再次加进响应。
- Content-Length 若存在必须唯一且等于对应长度；缺失时仍由有界 EOF、长度和完整 SHA 收束。超长只允许观察一个额外字节后拒绝，不写越界字节。
- 完整目标必须为 17,097,531 B / `557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13`。网络返回、写入及哈希是分立的可核字段。

输出使用 create-only，旧 wheel 不写；失败保留新根、流及已经写出的新前缀。源码对关闭、目录 fsync、来源末读失败置 complete=false。bootstrap 在结构化 child record 建立前失败时，只有原异常/Owner 日志，不能声称已形成完整 child 结果。

## 3. 原 Owner 与尾部失败

`run_ort_acquire.py:210–272` 只调用一次原 `owned_command.run`；签名与原 `owned_command.py:167–169` 相容。调用完成后重新读取落盘 receipt，而不把可变的 Disk.report 列表引用当最终原件。

`run_ort_acquire.py:284–360` 末尾核旧对象、7 新源/Auth/freeze、15 Owner runtime 和复制前缀首末一致；只有原 Owner 确认 group absent 后才哈希目标 wheel。不闭合时 wheel 标记 possible writer 且不声称完整库存。支持输出的 put 包含完整读回和 cleanup 增量拒绝。

RESULT 写出后仍可能发生 manifest/close 错误，故最终判据是 H0 + terminal summary.passed + 完整 MF/原件；RESULT.passed 单独不构成准入。EXECUTION_PLAN 已明确该边界。原 Owner 自身未改，本审不把它提升为全局无 writer 证明。

## 4. 精确差分与身份

BIO 父 `b3bcd0074c02b81ec9da752cf35dd498c3a14338` → `ea9747ec3e3ff622de8a9d3858be53cd26a96798`：2 hunks，+2/−2，仅说明和固定根。
support 父 `b025b4ecd36ec7ff205a0fbffcf3491f0da1af28` → `09681d786905044ec15979d0fd9b8fc7912f4b08`：5 hunks，+5/−9，缩到64 MiB/512 entries并拒绝原允许的venv symlink。
两份 patch 均独立零模糊正向和反向重构，与完整原字节相等；原 Owner `f63107c6786ada223029e7ea0a572b5ed796f783` 整字复用。

最终19 payload=107,881 B。freeze列7源=73,820 B，加freeze为8 native=75,008 B。全部交付 pin、MF、map、AUTH 与 REQUEST 的 source/freezes、root和预算一致；approved/accepted_by_Root 仍false，新actual仍null。

## 5. 有限预算

静态核同：H1080 / work1020 / final1060 / Owner930 / network900 / socket≤10 秒，MemoryMax256 MiB、CPU100；这些是请求上限而非已观测 RSS 或完成保证。

应用层读上界 =268435456+2097152+8388608+65536+17097532=296,084,284 B；写上界 =16777216+1114112+17097531=34,988,859 B。父 BIO 4096 reads；网络≤512 reads；目标最多完整长度，root磁盘64 MiB并检查2 GiB可用储备。正常10文件，manifest之前9成员；新源/Auth等固定输入计入同新根磁盘样本。原对象21 + runtime15 + 新源7 + Auth/freeze2 =45只读角色。时间/磁盘抽样保留实际间隔，不宣称连续反应时限或排除外部空间竞争。

TLS内部缓冲、HTTP头、页面错误及物理网络字节不在命名应用字节总和；预算正文明确未测，不置0。一次网络的未来吞吐、完整下载能否在900秒内完成仍未知。相同 wheel SHA 只获得后续部署输入，不替代原 METADATA 依赖闭合或13项数值资格。

## 最终处置

本限定审阅没有要求改源。Root可据自己的实际授权决定唯一新请求；本报告没有执行它。固定输入或收尾门失败必须保留，不能自动换源/重试或将旧失败重写。随后安装和数值准入仍属各自明确后继。
