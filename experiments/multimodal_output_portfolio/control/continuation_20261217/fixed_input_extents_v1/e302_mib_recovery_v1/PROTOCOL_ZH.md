# 20/2 failed successor 的 e302 独立完整 canonical 恢复

## 实际依据

父 job `1a28bdd9009-774e-6b9f` 已正常 failed/2，非 timeout，完整 stdout 126,495 B，stderr 0。
正常状态原字 Git `a25b895cfcc3486c2e920319864c2d6aaebbc279`；
完整 receipt 原字 Git `f08cca4de37be21c9d7943efa92b2240b8e263f3`，SHA256 `4476563b30e2db80fcaaddfd4d39395c1f71e50318c485a723042aa86aab63c8`。
其 40 parts 中 39 complete，五 canonical 中 e301/e303/e304/e305 complete；唯一 failed canonical 是 e302。
唯一 failed part e302_q2 收到严格 206 后 BODY_INCOMPLETE：预期 1,048,576 B，实际报告写入 736,987 B。
其 prefix SHA `5cd2ff7f03d60c9655b62c25257de7be2ef1e9e62ddb22919fd2ccefd7d0a79a` 为父报告；本新阶段不读取或复用该 partial。
父 reported body 40,788,489 B、wall 113.14605008717626 s、CPU 4.686847 s 保留，未将其成本归零。
更早 unknown 20/2 job `1a28bcea57c-774e-6ac3` 的 future fence、有限 unit/目录观察、历史 unknown/cost=null/quiescence=false 均保留。
作者完整读了上列 receipt/status；九个 e302 单独远端 record 正文未在此静审重新收取。
新源码在任何 GET 前会逐字读取并核父 source/receipt、e302 canonical、其八原 part records 及八 unknown 历史原件；失败即停。

## 新任务与精确范围

源码 `ndu-fixed-input-epic20-2-mib-recovery-20261218-v1.py`，
Git `fca4537ea6214f268c4fdffde77121d6cd301b2c`，30750 B，SHA256 `125bb08f44ae74762932bba6e0507b4b0bc2eea59c03ef7cef93f9f455b10eb1`。
新 create-only 输出 `ndu-fixed-input-extents-20261218-v1/recovery_epic20_subphase02_mib_01`。
新 receipt/binding 分别是 `hepta.fixed-inputs.mib-canonical-recovery.v1` 与 `hepta.fixed-inputs.mib-canonical-recovery-binding.v1`。
只恢复 e302：原 `epic16/P22_105` 字节 176160768..184549375，共 8,388,608 B。
固定八个相邻 1 MiB Range，URL/ETag/Last-Modified/完整对象长度 208,872,238 B 均从原 306 范围计划派生。
不重新获取其余 32 个 parts，也不读取或覆盖它们；父四个成功 canonical 保留，后续组装单独全盘验证。
e302 的七个曾成功 1 MiB parts 也不隐式混用；本次八段全部新取，再独立拼成完整 canonical。
计划网络 body 8,388,608 B，新完整 payload 存储 16,777,216 B（八段加 canonical）；该数不包含保留旧失败或 metadata 的磁盘占用。
新 normal key `ndu-fixed-epic20-subphase2-e302-mib-recovery-root-20261218-v1`，不是原 40 GET 请求 replay。

## 原预算与失败保全

正常 H outer 900 s、shared checkpoint 840 s、MemoryMax 1 GiB、CPU 100%、nice 5、最多两个 HTTP 线程。
单 socket 最多 20 s；每个新 Range 一次请求，不自动 retry、不继续其他阶段。
这是经 ROOT 审查后可追加的一次独立 900 s 恢复预算，不伪称父任务原预算没有累计成本。
transfer_part 与 assemble_extent 原算法逐字沿已审 MIBv2：严格 206/Range/长度/identity/强 ETag、完整流写和落盘独立 SHA/stat。
无新路由/镜像/认证、TLS 改动、profile 或 limit 放宽；分段不规避最终完整视频的 FSIZE/MD5 需求。
原 source 65,536 B、stdin 65,536 B、receipt 262,144 B 与所有沿用 metadata 检查不变。
partial、超时、失败 record 原样保留；不将失败前缀称已核完整输入。
840 s 是检查点与请求剩余时间约束，900 s 的实际监督与权威终态须由 ROOT 正常 H 回执证实。

## provenance 与接收

固定父失败集合必须恰为 e302/e302_q2 与 736,987 B；额外失败、错误版本或 record identity 差异都拒绝。
父原 40 records 的全集保存在完整父 receipt 的原始声明中；本阶段独立读取的 selected 9 records 是 e302 及其八 parts。
八件更早 unknown 原文从父任务目录读取、逐完整 Git/SHA/bytes 核并复制到新 evidence；不从 JSON 摘要重造原件。
新 receipt 的 parent 条目保留原失败状态、body/CPU/wall、source/receipt/status pins 和 unknown lineage。
parent receipt 身份固定不等于所有父大 payload 已被本阶段全读；后续 assembler 必须独立验证实际选择的四完整 canonical 与新 e302。
目前 unified graph/P 仍不接受本新 schema；不得把父 failed2 改成功或用 caller 布尔替代正常终态。
本包 prepared-only，实际 transfer/assembly/P/E/科学接受全部 false。作者无 H/HTTP/候选运行/AST/ref。
全部八个新 Range、PROCESS stdin/CREATE 原字和 16 组源码变更另附纯数据核验；七个核心函数逐字未改。
