# 第 18 批 1 MiB 恢复的显式后继 v1

## 固定任务与历史

本包只准备一次新的正常 desktop 作业。它不重放原请求，不启动或修改任何运行时。
原 18v2 作业为 `1a28bd288f9-774e-6b14`，request digest 为 `ccb51784461bdd076b29b925b276608a61629ad627f3310a2fbed9959f08c869`。
原固定请求、同 key 观测、最初 retirement_unknown、后来 confirmed future fence、指定 unit 两 scope 观察、原输出目录缺失及 SSH deadline 原文均完整保留。
原 SSH deadline 仅为运输错误，源码不将它解释成 job 目录不存在或历史未执行。
原请求未来启动已封存；历史 execution=unknown、cost=null、current_process_quiescence_verified=false、business_effects_reverted=false 均保持。
两 scope 的 not-found/inactive/MainPID0 是所指管理 unit 的有限观察；不是主机全局无进程证明。
九件固定原文总 18,875 B，逐 bytes/SHA256/Git 绑定；内容以原始字符串复制，不重新序列化 H 原件。

## 新身份与完全相同的科学输入

新源码：`ndu-fixed-input-mib-recovery18-successor-20261218-v1.py`。
Git `f219101c32f6a76d1265359de80a530282e1d652`，39378 B，SHA256 `26cde058c5af94335cbccee6bb549511c48a6a65ea4bdbbb6038950553f0d5f0`，533 行。
新 binding schema 为 `hepta.fixed-inputs.mib-recovery-successor-binding.v1`；receipt schema 为 `hepta.fixed-inputs.mib-recovery-successor.v1`。
新 create-only 输出为 `ndu-fixed-input-extents-20261218-v1/recovery_epic18_mib_02`；原 `recovery_epic18_mib_01` 不读写、不删除。
逻辑 repair_id 保持 `epic18_01` 以准确引用同一冻结八段计划；独立 attempt_id、schema、源码、正常 key 与输出目录共同区分本次新任务。
该 subrange plan 原字仍为 Git `06b6460c0933212f9d98f33fca654b1875d49db3`；没有重新选择目标或样本。
目标为原 canonical `e266`：`epic16/P12_05` 字节 218103808..226492415，合计 8,388,608 B。
拆为八个相邻 1,048,576 B 范围；固定 URL、强 ETag、总长 341,606,802 B 与 Last-Modified 均沿原计划。
原 18 批 failed2 的完整 208,871 B receipt、正常 H 失败状态、e266 canonical 与四个旧 part records 仍按原 pin 全读、校验并保留。
原 18 批 reported body 为 125,829,120 B；其四个 e266 旧 parts 报告写入零 B。未知恢复尝试的成本没有推成零。
本次完全重取 e266；不读取任何未知尝试的 payload 或旧 partial，也不复用其可疑字节。

## 资源与 HTTP

每次正常 H outer=900 s，代码 shared checkpoint=840 s，MemoryMax=1,073,741,824 B，CPUQuota=100%，nice=5。
单 socket 上限 20 s，最多两个 HTTP 线程，每段一次请求，不自动 retry、续阶段或调度其他任务。
相对原未知尝试，明确新增至多 900 s 的一次后继预算；不把两次预算合称原一次预算。
计划新网络 body 8,388,608 B；八段加最终 canonical 的完整文件存储为 16,777,216 B。
失败 partial、原 log、metadata 也可能留存；该 payload 数不是全部失败磁盘成本或峰值 RSS。
严格 206、Content-Range/Length、identity 编码、原强 ETag 与完整 disk SHA/stat 的原 transfer/assemble 实现逐字未改。
保留正常环境路由、TLS、匿名原 URL；不修改 profile、凭据、全局限制或旧目录。
资源观测、plan 所要求的完整最终文件 FSIZE、可用盘与 cgroup 检查沿原 source；分段不绕完整文件准入。
输出 SOURCE/BINDING 各 65,536 B cap 与 final receipt 262,144 B cap 不变；final cap 不能证明未来全部小原件已收回。
840 s 是代码 checkpoint/请求剩余预算，900 s 必须由 ROOT 实际正常 H 外层与终态证实。

## 接收与边界

原未知输出在新网络前及结束后均须仍不存在；新目录原子 create-only 在任何新 GET 前完成。
若旧输出出现或新目录已存在，失败保全，不删除或覆盖后再试。
未来验收须有本次正常 H 权威终态、完整 receipt、八个 part 原记录、canonical 原记录及独立全文件身份。
成功只证明 e266 的新传输与拼接；不证明整个 16 视频已组装、publisher MD5 已全核或任何模型/encoder/科学执行。
既有 unified v7 graph/P 尚不自动接受本 schema；后续必须显式绑定真实新 provenance，保留原 unknown 与 failed2。
本包实际 executed=false、input_complete=false、P/E_admitted=false。
作者仅做纯文本/JSON/身份核验及 Git blob 保全；未执行候选、AST/import、H/HTTP 或 Git refs。

## 精确变更与请求

源码相对 `3b635188abb806bb553a347c40689cf29eec8c6a` 为 16 个声明替换（19 个单点操作），按保存位置正反逐字还原。
need/failure/encode/frozen_producer/expected_plan/parent_originals/transfer_part/assemble_extent 八函数原字相同。
新 normal key 为 `ndu-fixed-epic18-02-mib-recovery-successor-root-20261218-v1`，仅 ROOT 可执行 PROCESS。
CREATE 仅 host/path/data_base64/expected_version 四字段；expected_version=absent，未使用 mode 参数。
PROCESS stdin 是完整 BINDING 原文，不拆包、不压缩、不下载额外输入。
