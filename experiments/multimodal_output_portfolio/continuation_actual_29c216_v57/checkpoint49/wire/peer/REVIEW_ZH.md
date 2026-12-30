# wire-host v1r1：WH-B01 / WH-B02 独立限定复核

## 结论与身份

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY_WH_B01_WH_B02_CLOSED。** 两项已知必须修正问题在本次冻结源码中均已关闭；本次限定差分范围内没有新增确定的必须修改项。这是源码与交付绑定结论，功能运行和 fresh saved-reader 的实际结果仍为 `null`，四项 root flags 仍为 `false`。

本结论唯一绑定 `runtime_hia/fresh_result_wire_host_v1r1/source_package`：

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 17,553 | `a7e5c828c7f578093635623791ac114c8197b30d097f371626c96809d52eb483` |
| SOURCE_ORIGINALS.zip | 452,525 | `3131659143b3666764ca66254af22e48b0602aaea33a210e1b76607aedb6f41a` |
| saved/whr_lifecycle.py | 6,046 | `80bf7d4ca23e75926392bbdc04e8bb6f00b82f7e60b324e3d8018ffa0fffecd0` |
| source/wh_common.py | 32,678 | `322cbef4960e840c7f6971c42d1bfc159fadf7b8d6b4a0b4250419d67f9f2a0b` |
| 外部 INSTALL_SOURCE.py | 10,183 | `cdbacba9dd4431730b5928a54b0a5208451e93e9ed1c415e00d3b5bb40a53b87` |

完整源码为 103 个 payload 加 manifest，共 104 个 ZIP 成员、29 个 Python 源文件。外部 installer 另计一个 AST。所有成员均完整读取、CRC/EOF 与 SHA/长度核对，并与当前冻结源逐字相等；展开总量 1,024,232 B。没有把作者自己的静态核验结果当作本报告的独立验证。

## 审阅继承范围

本审阅者是原 c017 wire qualification 的作者。本报告只对 runtime_hia 新 host 实现的后继修订作独立审阅，**不声称为原 c017 整包增加了一次第三方数学审查**。

此前完整 b90a host peer 位于 `repo_audit/fresh_result_wire_host_peer_v1`。其报告 15,429 B / `09b02946a5af8678a9e9d82189cceae9dac1c2edf21d7c8bf78aec4d371255bb`，完整 71 成员 peer ZIP 2,363,483 B / `8a363d7d43ddaf1d36c6bfc30c68386e11363013f59e3223379a15f7849c1b05`。旧报告结论继续为 `HOLD_SOURCE_REVISION_WH_B01_WH_B02`，没有改写或追认。

本次全文阅读新 `whr_lifecycle.py`、外部 installer、完整 48,718 B / 1,088 行 source 差分、行为补丁、installer 差分、修订说明、冻结 handoff、三份待填执行请求、资源与 review 模板。其余五个 host 活跃文件与 b90a 逐字不变；`wh_common.py` 只有 task/profile 两个身份字面量变化。对这些未变实现，继承旧 peer 的完整正文审查，再以完整字节核对确认继承有效，没有把 AST 或 import 名称记作本轮全文重审。

`READSET.json` 分列正文、完整差分、继承字节、元数据和原件档案范围；`STATIC_METADATA_CHECKS.json` 保存本审阅者执行的 854 项纯元数据关系。没有执行任何被审项目函数、wire、数学、候选、host runner 或 saved-reader，也没有 H、云或 Git 操作。对负例的结论来自源码分支推导，不是声称已经运行对抗样例。

## WH-B01：两个层级的日志计数类型门

旧版只将 status 中的 `seen/stored` 与重建流长度比较。Python 数值相等允许 `False == 0`，因此空 stderr 的计数字段可被 bool 冒充。

新代码在任何计数数值比较之前，依次要求：

1. `status.log_bytes` 的类型严格为 `dict`，键集恰为 `stdout`、`stderr`。
2. 每个流的计数对象类型严格为 `dict`，键集恰为 `seen`、`stored`。
3. 两个值均满足 `type(value) is int` 且 `0 <= value <= 262144`。
4. 随后继续原有完整等式：实际累计字节数、公开分页 size、seen 与 stored 全部相等；EOF 必须为 `True`，error 为 `None`，truncated 为 `False`，synced 为 `True`。
5. 完整 stdout 必须逐字等于保存 receipt，完整 stderr 必须为空。

字典与键集检查位于访问计数字段之前，严格 int 检查位于范围与相等比较之前。缺键、额外键、bool、浮点、字符串、负数及超过 256 KiB 的计数均不能通过该门；没有转换或默认填值。原分页的 offset / next_offset / size 严格 int、EOF 严格 bool 和每页字节/文本对应检查保持原字。两层新键集门不会替代完整流或 receipt 等式。

因此 WH-B01 在本版源码范围内关闭。该结论不等于已经核过未来某一实际 status；后续仍须提供同一真实 job 的完整原始分页及终态。

## WH-B02：原始 request_fingerprint 的严格 u64 保全

新代码在取得原 job 后、成功 launch 字段关联之前，要求 `type(job.get('request_fingerprint')) is int`，且范围为 `[0, 2**64)`。随后返回的 lifecycle 对象直接取同一 `job['request_fingerprint']`，没有 `str()`、`float()`、`int()` 转换或重新计算。

原输入链保持：完整 H 原始封套保存；唯一 content text 原字进入 Python JSON parser；Python 整数值经保存结果的 JSON encoder 原值输出。原 `READ_HOST_SAVED.py` 未固定丢弃这个新增 lifecycle 字段，完整 lifecycle 对象进入 saved 结果。原 `Cache` 对原封套字节的留存、源与 normal 身份检查均未删除。

源码因此拒绝缺失、bool、字符串、浮点、负整数及 `2**64` 以上的值，保留 `0` 与 `2**64-1` 的合法整数。这里没有复现 H 的 fingerprint 算法，也没有证明 fingerprint 本身唯一或无碰撞；所关闭的是原字段类型、范围和原值输出的遗漏。旧发现也不是一次已经观测到的 JS 舍入事故。

因此 WH-B02 在本版源码范围内关闭。后续真实验收仍必须使用原始 H content text，不能用经过其他数值系统重序列化的摘要代替。

## 完整差分与未变行为

以旧 b90a 的 99 payload 为基，本版有 83 个父 payload 原字不变、16 个修改、4 个新增，没有删除。manifest 自身另计。完整 source 差分已经由实际 preimage/postimage 独立重新生成，并与作者 48,718 B 差分完全相等。

| 类别 | 实际变化 | 审查结果 |
|---|---|---|
| `saved/whr_lifecycle.py` | 上述两个门和一个原 fingerprint 返回字段 | 唯一行为修正；完整行为补丁 2,686 B 独立重建相同 |
| `source/wh_common.py` | task/profile v1 → v1r1 | 逆替换后与旧文件逐字相同 |
| 五个其他 host active | 无变化 | RUN、input、archive、fresh saved 及 metadata 全字相同 |
| 模板、资源、README、cloud scope 等 | 新身份；STATUS/LINEAGE 增加原 HOLD 来源 | 数值/资源/案例门未变；所有 root flags 未填 |
| 四个新增 payload | 修订文稿、精确补丁、旧 MF、旧 HOLD 来源 | 不增加可执行科学入口 |
| 外部 installer | 新 root、ZIP pin、MF pin、104 成员数与两个 schema 字面量 | 逆替换后全文件与旧 installer 相同；资源及耐久逻辑不变 |

完整 c017 37 成员及其中 11 个 wire/reader/依赖原件全部逐字保留。12 个正例、35 个负例、74 / 109 次登记调用、3 个顺序 child、6 份完整 stream、13 个原 artifact 角色以及成功时 50 成员闭包保持原合同。fresh saved 仍只调用原 `wq_verify.verify` 检查保存关系，不重跑 wire suite；没有把这一复用宣称为新写的独立数学算法。

## 新身份、normal 与安装闭包

新任务固定为 `ndu-fresh-result-wire-host-29c21622-v1r1`，profile 固定为 `ndu.fresh-result-wire.host.v1r1`。ROG 根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-fresh-result-wire-host-29c21622-v1r1`。四个正式请求分别使用新任务的 `-source-install`、`-run-once`、`-make-saved-input`、`-saved-once`，不存在沿用旧 b90a key 的路径。

安装 normal 的 `args[-1]` 与外部 installer 10,183 B 完全相同；`stdin` 与 `INSTALL_PACKET.original.json` 的 603,718 B 完全相同。packet 的 base64 解码后等于整个 452,525 B source ZIP；MF 与 104 个成员的闭包一致。安装 stdin 小于原 1 MiB 上限，完整展开量也小于 1 MiB；后者并未用来提高原 4 MiB 源展开帽。

三份后续 normal 只填入本版 MF；root review SHA、完整 root review 原文、真实 saved input SHA 等未决项仍是显式占位。它们必须由根读审真实证据后填写，当前不能直接作为成功运行证据。旧 source install 的成功只属于 b90a：本报告完整核对作者保全的旧 normal/start/status/read/result/admission 六原件，未将旧安装算作新源安装或功能执行。

## 资源和失败保全范围

资源合同除 profile 名称外与父版逐字一致，原资源证明也逐字一致。

| 阶段 | 工作 / 关闭 / 绝对秒 | CPU 秒 | AS | H normal |
|---|---|---|---|---|
| source/AST 安装 | 90 / 30 / 120 | 90 / 120 | 256 MiB | 180 秒、512 MiB |
| 三 child 功能运行 | 180 / 60 / 240 | 120 / 150 | 512 MiB | 300 秒、1 GiB |
| 每一顺序 child | 共享 180 秒工作截止，每阶段至多 60 秒 | 30 / 45 | 256 MiB | 同一 host 运行内 |
| metadata | 60 / 15 / 75 | 30 / 45 | 256 MiB | 90 秒、512 MiB |
| fresh saved | 60 / 15 / 75 | 30 / 45 | 256 MiB | 90 秒、512 MiB |

请求均固定单 CPU、nice 15。功能 raw / ZIP 帽仍为 36 / 40 MiB；saved 所需完整输入上界 51,118,080 B，即 48.75 MiB，saved raw / ZIP 帽 60 / 64 MiB。6 个 child streams 的预留、phase 原件预留、非退款 charge、完整原始 source 与状态/失败 prefix 保全、绝对关闭 handler、owned child kill/reap 和 create-only 写入全部继承原实现。本版增加的一个 u64 字段没有改变这些有限帽。

这些是资源超限失败门，不是一定在预算内完成的性能证明。成功 archive 必须经过实际完整回读；硬截止触发时只能声称已实际耐久的 prefix，不能凭源码推定一定产生完整 archive。此次没有进行任何限时或崩溃实验。

## 后续最小实际准入

根完成独立读审后，依新任务身份安装本版源码，并完整读回实际安装结果；此后再填写四项 review flags 与相应 pin。功能请求须保留实际 normal/start/status/所有日志页、完整原始 source before/after、50 成员成功归档或明确失败 prefix。fresh saved 必须消费同一次新的功能原件，完整核 source/normal/job/receipt/ZIP/案例与两个新增严格门。未知或失败结果按原合同保留，不能自动换 key 或把旧 source-only 安装升级为数学成功。

本报告不修改 author 冻结源、旧 peer、旧安装事实或根 flags。新修订功能实际、saved 实际及 root 最终执行决定均未代填。

## 本地交付与核验记录

`CHECK_METADATA_ONLY.py` 是本审阅者的纯 stdlib 元数据脚本，已执行一次，完成 854 项关系；其输入为冻结字节、ZIP、JSON、AST 和 normal，没有导入候选代码。结果为 `STATIC_METADATA_CHECKS.json`，120,070 B / `1e795246a7b00658c79129d285b619f3b2c86abafd6ff9508ed945c8c158d6ea`。

本包保存新 source ZIP、全部修改/新增正文、完整 source/installer 差分、installer、原始 install packet 与四份 normal，以及旧 peer 的报告/发现/MF/readset/handoff 原件。旧完整 71 成员 peer ZIP 在原 delivery 和作者的 `preserved_b90a_peer` 中均逐字保全并再次完整核过；本包以精确双 locator 和全 SHA 关联它，避免再次复制其未变大读本。`PEER_MANIFEST.json` 与 delivery handoff 给出本次完整交付 pin。
