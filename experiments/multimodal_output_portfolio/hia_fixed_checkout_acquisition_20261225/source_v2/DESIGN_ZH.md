# 固定 Hepta 提交的隔离获取 v2：仅资源和任务身份修订

## 已发生事实与本候选状态

本候选尚未运行、AST/compile、fetch、checkout、Hepta/Z3 导入、SMT 或 native 调用。它基于已发布 `4bf0efd98e127f967fa19c9b43bbd3c56bedee36` 的九文件获取器，旧 SOURCE_MANIFEST 为 `c111632386f3fbad68488c75ee1474c8333728fa76c26728dba3606af7fd96b2`。旧九文件逐成员 bytes/SHA 已从不可变 Git 原文复核；旧目录和全部原件不改。

旧作业 `1a2b0772ae5-d253-2bdcc` 的原 `03_fetch.RETURNED.json` 表明：一次 Git fetch 已启动，在 269.9614200599026 s 因 270 s 内部期限抛 TimeoutError，本任务终止自己创建的 child group，returncode=-9；原 EXECUTION work_completed=false。原 receipt 留存 20,897,240 B/32 成员完整原档，SHA256 `4945e005564c59f9977ea5e7ed10febecaf01c1f291c30e66cd38725c2b866dd`。本次实际只读回三份小原文及其 SHA，没有重读或修复这个原 ZIP。父代理另已核临时 pack 为 20,832,255 B、Git trailer 不匹配：不作为完整仓、不尝试恢复或导入。

新配置宿主发现只是有界只读证据：两个泛 Hepta 项目名扫描触及自身上限，未核到目标提交；五个宿主的精确 Hepta/hepta 常见目录检查也未核到目标候选。不能据此声明宿主全局不存在。当前正常 HIA describe 返回的是既有历史失败 operation；不将其旧路径错误当作新的当前文件检查。查找没有执行新 fetch/checkout/Hepta/Z3 或科学。

## 唯一执行语义变化

`acquire_once.py` 只有七处精确替换：内部总工作截止 270→1800 s；新 TASK、OUTPUT、archive、receipt 路径；结果 schema v2；所记录正常 host 硬 timeout 300→1860 s。原 `status --porcelain=v1` 保持原字。全部 Git argv、credential 行为、环境身份拒绝、逐阶段原件保全、每文件实际 Git SHA1/SHA256、固定提交/tree、八个 HIA base identity、完整 clean-worktree 验收及所有非时间 cap 都保持原字。

1800 s 是一个明确上限，不是人为等待；1860 s 由正常 h supervisor 请求为硬外层上限。旧 270 s 只证明本次正常获取在原期限内未完成，没有证明其余时间需求、吞吐稳定性或服务端原因。本候选不声称 1800 s 必定足够；若仍不能完成，保存这一版本首次失败，不再自动换 key/目录重投。父 I/O、调度和归档不是硬实时，60 s 差额不是可保证的收尾时间；外层可能只留下已持久化前缀。

唯一入口是新的 `/home/qian-qi/work/ndu-hia-efc259-clean-29c21622-20261225-v2`，key 为 `hia-efc259-isolated-acquisition-29c21622-20261225-v2`。它是旧已知失败之后的新版本，`retry_count=0` 仅表示本版本 wrapper 不重试，不抹除旧获取尝试。新 repo/evidence 若已存在立即拒绝；不检查、读取、复制、接续或删除旧 repo/partial pack。

## 不变的完整身份门

目标 `TrillionniumFoundation/Hepta@efc25976cddc127aca6ec763aea404a723adc7e1`，tree `afcb128d7e718332bf4995105c331b1ed75b969c`；非截断 API 树 4,515 blobs、133,077,868 B、无 symlink/submodule。取得的是 shallow history 下完整 tracked tree，不是把八文件 archive 宣称成完整 Git checkout。

正常 PATH Git realpath/SHA 记录前后绑定。固定 HTTPS URL、固定完整 commit SHA、一次 depth=1 fetch，不改 remote/服务 owner/系统配置，不使用 raw SSH、替代端点或缓存凭据。普通系统 credential helper 保留，禁止终端提示；不读取、输出或拷贝 credential 配置/secret。已有 relocate/trace 名称拒绝、HEPTA_RUNTIME_JOB_ID 唯一 job 身份及父子前后检查不变。

原九阶段顺序及全部文件核对不变：版本、init、fetch、detach checkout、原 commit 对象 SHA、HEAD、tree、完整 NUL ls-tree、4,515 个实际文件内容/模式/数量/总字节与八源身份、最后全 untracked 空状态。不能用 API 文本 snapshot、修改 HEAD、稀疏文件或损坏 pack 绕过它。Git SHA1 仅用于既有对象身份的一致性检查，不涉及密码分析。

## 不变的资源和失败边界

100% CPU、1 GiB MemoryMax、nice15、至少 1 GiB 开始 free；repo+evidence 512 MiB、32,768 entries、每 tracked file 16 MiB、完整 ZIP 514 MiB。文件门是监测/返回准入，不是预分配磁盘额度；超门时留失败/前缀，不截断原件。每至多 .5 s 轮询 child 与目录，内部期限只终止本任务 own process group。开始后没有第二次 fetch 或自动重投。

全部 INTENT、stdout/stderr、RETURNED 在判断 code 前原样保留，finally 独立尝试 job-after、failure、EXECUTION、manifest、完整 original ZIP、receipt。完整 archive 仍需逐成员 SHA/CRC 验证；任何保全失败都使最终不通过。根须再核实际 h exit0、complete/durable streams、无 finalization error；source 内 passed 不能替代外层事实。

## 执行前与成功后的范围

此包只交源码和合同。根完整审查、发布不可变源并逐字回读后，才可静态物化到新 source、创建新 task parent 并提交一次正常 h 获取；实际 source commit/MF 由发布填入。当前 0 新 acquisition 执行。获取成功也不自动授权 overlay、环境捕获、Hepta/Z3 导入、SMT 或任何 native 科学资格；后续仍按其独立冻结合同准入。
