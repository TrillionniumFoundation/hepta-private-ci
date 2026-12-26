# Desktop 只读续查包独立源码审阅

## 结论与范围

对最终索引 `491a9cdc19707817dcb041ac95509b176aa86755`（8,718 B，SHA-256 `6eff20fae29c8cef84450b119248218dfb80339f149e6d64bbc911617246f917`）及清单 `4dadf0bafcc13ca35af0cea75f2d5957400d8ada` 的本次限定审阅，未发现新的确定源码阻断。无需因本报告修改冻结源码。这是源码与固定原件的接合审阅，不是程序运行、Python 编译资格或新主机观察。

完整读取新入口 602 行、父差分及最终计划/预算/分区/请求；父源与所有输入原字均已取得。15 个直接 Git 对象、854,420 B 完整字节首末回读相同。包自身是 8 payload / 617,088 B；另有 INDEX 与 MF，不能把审阅依赖数称作新 payload 数。未调用 H、宿主、候选、编译器、模型或网络下载，未更新普通 ref。

## 1. 原 H1 与四份固定原文

原桌面作业 `1a2b4979036-d253-35c88`、digest `168f098fab72bdd734648002af0ca9a797801294d328483b44c9039d8f22bc54` 来自正常发表 `ecda94fb8f327e015d98066335b48ee166db4230`。源码硬绑定其 exit 1、failed、complete/durable/terminal、stdout 75,853 B / stderr 0 及原工作截止错误；Root 原审阅明确没有完整末次 metadata pass，原 13 项科学资格未执行。新包保留这些事实，不把旧 H1 改成 H0。

INPUTS 中 original inputs、original observation、H status、Root review 四份嵌入原文，与独立取得的四原件逐字及完整 SHA 相同。原 compiler profile 的嵌入原文为 64,682 B / SHA-256 `76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4`。请求传递原始 UTF-8 字符串；Python 内置 JSON 解析保留整数纳秒，未把这些纳秒经 JS Number 重新序列化。静态分区计算没有产生替代 metadata。

新入口还核相同主机名、machine、kernel、uid/gid、解释器路径、完整 Python version 和 minor。此为明确的续查目标条件，不证明解释器或整个系统发生了新的数字运行时资格。

## 2. 116 名字的固定分区

原预期名字由 97 compiler 对象、5 manifests、2 fixed tools 和 12 固定样本组成，共 116，预期 653,517,966 B。原 H1 仅留下 99 行：

|原状态|数量|新包行为|
|---|---:|---|
|完整哈希匹配|78|仅当前 metadata 接合，不再读内容|
|完整哈希不同|7|保留差异和原实际字节 pin，仅当前 metadata 接合|
|固定路径或父目录缺失|13|在新窗口各尝试一次固定补读|
|started|1|原 crtbegin.o 仍是未完成，进入固定补读|
|尚未访问|17|进入固定补读|

故新内容读取许可恰是 31 个固定名字；85 个历史完整哈希共 600,962,050 B 不重读内容。独立按原 99 行重新导出的四个名单与 INPUTS、FIXED_PARTITION 一致。7 项差异的 expected、actual、原 status 均与原 H1 相同，没有把 differences 变成 matches。

对复用 85 项，源码要求当前 regular 文件的九字段完整 stamp 等于原 before_metadata，并核原 actual 字节数、SHA、blob identity 与原 matches 算式；首次当前接合和本轮末次接合都记录当前 parent identity。出现漂移直接失败，没有自动把该项加进 fresh 全读名单。

原 H1 输出没有历史 parent chain，新包明确 `no_historical_parent_chain_in_original_output=true`。本轮只能证明当前父链前后相符，不能补出旧父链或证明期间没有外部写入。结果是“85 历史内容证据加本轮接合 + 最多 31 本轮内容尝试”，不是一次 fresh 116 全哈希或原子快照。

## 3. 补读、缺失和未知结果

新补读沿原 nofollow / held-dirfd 读取实现。每个名字预先记录 started；仅普通文件在固定单文件上界内进入全读，记录完整哈希、打开 fd 的首末 stamp、目录项 stamp 和重新解析路径的父链。文件增长、替换、漂移或不可读不能被记为 complete match。

31 项中再次缺失、非普通文件或超过固定大小帽会留下该路径的明确观察状态，不补造内容哈希，也不临时搜别处。未解释的失败/变化路径不能自动重读。正常 missing 不等于依赖已可用：`qualification_ready` 始终为 null，缺项可以出现在一次完整的负面库存报告中。

metadata-only 的 182 个旧运行时路径、7 个模型路径、15 个已知根、1 个 alias 及最多 12 个由当前 sysconfig 推导的标准 package 路径沿固定集合观察，不扫描目录、不 import numpy/onnxruntime/tokenizers。未知 presence 保持 exists=null/error；观察报告完成不等于这些未知项已解决。

## 4. 末检、关闭与失败前缀

所有已观察正项进入 FINAL_STAMPS，missing 项进入 NEGATIVE_PATHS。末检要求两集合不交：普通文件和 symlink 比较完整 stamp/父链（symlink 含目标文字），目录只比较已声明的稳定身份五字段及父链；每个负项必须仍是 FileNotFound。负项后来出现、不可访问或末检未完整完成，均不能产生 observation_complete=true。

work 和 final 分阶段截止。工作异常保留已完成/started 行及 IO；顶层已记录的 first_error 不会被后续 final_errors 覆盖。close_fd 的继承实现记录关闭错误并抛出，完整结果要求 close_errors 为空。这里不把简化异常 JSON 说成完整底层异常链；在读错误与关闭错误同时发生的情形，ExitStack 仍按其继承语义传播异常。没有关闭失败被当作成功的路径。

完整成功条件还要求 WORK_COMPLETE、完整 metadata 末检、无首错/收尾错/关闭错且耗时小于 final 上限。stdout 短写或 flush 失败不能成为可接受 H0。若 JSON 超过 2 MiB，入口输出显式失败摘要并退出非零；摘要不冒充完整库存。硬终止可能无完整 JSON，必须按实际 H 与原 stdout 前缀处理，不能据本源码预填成功。

## 5. 父差分与请求

父 `f335a91ffdde0eeb4073246799363dde2838e712` → 新入口 `0a79643b4a383fcadda83abe2bb644b6992d313b` 的补丁 `05f5de974adb72a8acf108349eaca8f57e387a4c` 经独立正反重构，12 hunks，+218 / −45，逐字相同。独立比较有 19 个旧 helper 保持原字；作者列出的 15 个 IO/解析 helper 是该集合的子集。改动集中于 clock、presence、run 和新增 final_metadata。

REQUEST 的 executable 为 /usr/bin/python3，参数 -I -S -B -X pycache_prefix=/dev/null -c 后的源码逐字等于新入口；stdin 逐字等于 237,401 B INPUTS，长度与 SHA 实参一致。唯一新 key 为 `ndu-mm384-desktop-dependency-continuation-282018167c22-v2`；工作目录 /。此审阅未派发该请求。

## 6. 明确的预算变化

|边界|父请求|新请求|
|---|---:|---:|
|H 外层秒数|120|300|
|work / final 秒数|100 / 115|240 / 285|
|MemoryMax 请求|256 MiB|256 MiB|
|CPU 请求|100%|100%|
|文件 requested/returned 字节帽|1 GiB|各 128 MiB|
|read 调用帽|16,384|4,096|
|open / metadata 调用帽|16,384 / 32,768|不变|
|stdout 上限|512 KiB|2 MiB|

31 项固定预期字节 51,457,749，加每项 1 MiB 余量得到 83,963,605 B。再加 31 项文件 EOF 请求、两次 meminfo 上界 32,768、一次 cpuinfo 上界 262,144 和三个 proc EOF，得到 84,258,551 B 的正常文件/proc 读上界。短读仍分别受 4,096 read 次和 128 MiB requested/returned 硬门约束。stdin 单独一次 read(n+1)，n=237,401；不能与文件字节账混淆。

这些是源码/请求上限，不是实测 RSS、吞吐、足够完成时间或物理 I/O 总量。应用内时钟检查不提供单个阻塞 syscall 的精确额外耗时保证，外层 H300 是另一个终止边界。loader/stdlib 隐式 I/O 未冒充计入应用 read meter。原13项科学运行的 free floor、8 GiB memory 与活动根帽均未因此被批准或变更。

## 7. 接受边界

Root 后续仍需按同一新 request identity 核真实 terminal、双 EOF、完整 stdout pin 与 observation_complete；任何未知结果保持未知，不自动重试。新包不接受 current compiler snapshot、不形成 numeric epoch、不授予科学或写入权限。本审仅认为冻结实现与上述固定续查范围相接，未见新增确定阻断。

源与证据的完整 pin、独立精确检查和首末读取范围见本报告随附 STATIC.json 与 SOURCE_READS.json。所有新运行字段保持 null。
