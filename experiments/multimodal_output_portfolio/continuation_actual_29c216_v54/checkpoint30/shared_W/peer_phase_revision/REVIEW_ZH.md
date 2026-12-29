# W v1r2：phase ABI 最小修订独立审阅

## 结论与范围

结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY_PHASE_REVISION**。本轮未发现声明范围内必须阻断的新源码问题。已独立审查 `dfdb` v1r1 → `b40d` v1r2 的完整差分、所有本次可达 phase 调用、packet identity 传递、producer / saved-consumer 标签一致性、来源安装和正式 normal 连接。没有运行 producer、saved reader、模型、codec、native、梯度、数值 helper 或新科学任务；没有 H 调用或 Git ref 写入。

这是针对一次已定位 ABI 失败的增量源码审阅。此前 source peer 不等于此次新作业成功；本报告也不填新 producer 或新 reader 的实际结果。旧数学、质量门和外部来源准入沿原合同保留，不凭此静态审阅宣称全部动态路径成功。

| 身份 | 字节数 | SHA256 |
|---|---:|---|
| 父 v1r1 SOURCE_MANIFEST | 49,557 | `dfdb53714a206f93e84348c69477121fc391cac0307e269d95e5e2a8baae4ae0` |
| 新 v1r2 SOURCE_MANIFEST | 52,491 | `b40d5d93e3138d610e4d5f268eb343ee888605ef69b2f309a8c79d22059eaf0e` |
| 新 SOURCE_ORIGINALS.zip | 3,137,739 | `59f0a769d90c416a86ba1669701e2bc9ea6bc0b3363502408a35f760d2faa0d7` |
| 作者 HANDOFF | 4,285 | `5be641e7c1fe6bebb59844e856ffa739ce9794ba841a96ec648fe945039688fe` |
| 本次独立完整 metadata 检查结果 | 646,584 | `5fcac9555327a4a18a4a91dad15b47355b53c2d746eacf5f98afa2de28fcc825` |

固定源码目录为 `runtime_hia/ordinary_hard_J_shared_W_v1r2/source_package`；交付目录为同级 `ordinary_hard_J_shared_W_v1r2_delivery`。上述路径均相对本工作区根 `/workspace/library-files/hepta_private_ci_29c21622_work`。

## 1. 失败事实保留

已完整静读并逐 SHA / CRC / EOF 核对新包所含两个旧失败 ZIP：

- v1 metadata 失败：6,090 字节、6 成员，SHA `2b145a9402d6f995e7f6ac6f18994d02c612fab4be717531182043e8c68526a0`。
- v1r1 producer 失败：125,066 字节、15 成员，SHA `d78117745928879e1d82c00e8259c5a1bfc1ab5f8da126121a088cfebc11503f`。

后者 `PROCESS.json` 与 `FAILED_PREFIX.json` 保留实际 `ValueError: Finite named phase`；trace 在 `ow_experiment.run` 第一条 `capture.set_phase('saved_B_after_admission')`，随后进入原 `gc_capture.Capture.set_phase` 和原 `gh_retention.Store.set_phase`。`native_sessions=0`、commands / contexts 为空，`passed_before_archive=false`、`preservation_errors=[]`。完整 evidence INDEX 只有 `ow.failed_prefix` 一项，phase 仍是初值 `admission`，return_counts 和 stencils 均为空。它不是完成 baseline 或完成端点后的数值 HOLD。

旧 `RETENTION_CLOSE.full_readback.passed=true` 只说明当时唯一失败记录已完整保全，不能覆盖 `PROCESS.passed_before_archive=false`。两次失败都继续是失败，旧 key、旧源和旧输出未被改写。完整工具封套与根端 `root_shared_W_v1r1_execution/SCIENCE_FAILED_ORIGINALS.json` 逐字相同。

## 2. 精确差分

父本 282 payload 中 270 件逐字不变，12 件变化，新增 17 件，无删除；新包 299 payload，加 MF 共 300 ZIP 成员。141 个 Python 文件均独立 AST 解析。

除 `metadata/AST_DRAFT.json` 的来源记录更新外，全部变化都由以下两种精确替换解释：

1. 本任务 namespace / key 的 `v1r1` → `v1r2`，只影响当前源根、当前观察/metadata/运行/保存输出和 normal 的身份。
2. `source/ow_experiment.py` 唯一调用 `capture.set_phase('saved_B_after_admission')` → `capture.set_phase('saved_b_after_admission')`。

独立生成的逐行完整 patch 与作者 `V1R1_TO_V1R2_EXACT.patch` 全字一致。全部 1,070 个函数/类 AST 节点中，只有 `ow_experiment.run` 包含该 phase 常量变化；将这一项按上述精确规则对应后，其余函数/类 AST 全等。未修改数值函数、继承验证谓词、目标、固定 owner、费用、候选步长、预算、资源限制或质量接受门。

没有全局把大写 B 替换成小写 b。`ow.saved_B_after_admission` 是保存 **label**，不是 Store phase：producer 继续用该原 label 写记录，`saved/ow_saved_origin.verify` 继续用该原 label 读取。这一连接原字不变。

## 3. 全部可达 phase 与 packet ABI

独立枚举从实际 source AST 出发，未调用项目函数。新 producer 的 19 个调用点来自 `ow_experiment`、`ow_inputs`、`ow_endpoint`、`ow_codec`。调用变量的有限域由原入口检查和循环确定：

- endpoint 严格为 `current`、`trial0`、`trial1`；`ow_endpoint.run` 与 `ow_codec.emit_and_seal` 均有成员检查。
- 输入 packet 正好两件，`ow_inputs.load` 逐一比较原 `R.PACKETS`；行索引只为 0、1。
- 两 proposal 来自固定 `(0,1)`，trial 名称由这两个 choice 构造；`read_prefix` 的 current / trial 名称无外部自由字符串入口。
- `score` 使用本端点刚产生的同一 sealed value，不从任意标签重新构造 endpoint。

逐词集合含初始 `admission` 共 **45 个词**，最长 **30 字符**。全部通过原谓词 `[a-z0-9_]{1,64}`。完整每站点表达式、行号、可达词集合、packet 参数均在 `STATIC_VERIFICATION.json.phase_sites`；完整词集在 `phase_words`。

| 连接 | 必要关系 | 本次核对 |
|---|---|---|
| Store / Capture | 原 `Store.set_phase(phase, packet_identity=None)` 先 gate、核正则，再校验可选 digest；Capture 只转发原参数 | 三份原文件完整复制、SHA 同 58b6 和旧实际 SOURCE_BEFORE，原规则未改 |
| 正向 row | 在 `gc_forward.generate_row` 前设置该 endpoint / row 和 `packet.identity` | 原同一实际 packet 参数，无替换 identity |
| emit / score | 每个 row 在 codec 前再次设置其 packet identity | 与实际 row / sealed endpoint 同源 |
| 原 reverse | 本次唯一传入 callback 是 `gc_reverse.consume(..., set_phase=capture.set_phase)` | 两个原调用：每 row 的 `center_reverse` 带该 row packet；汇总前 `center_reverse` 清为 None |
| shared W 反向 | `iw_projection.backward` 要求原 return receipt 的 `phase_id == 'center_reverse'` | 返回 label、原 row/input/tape 连接均未改 |
| target release | generation seal receipt 必须 `phase_id == endpoint+'_closed'` | producer seal 在该 phase 写入，Targets.release 原检查未改 |
| saved scope | 以 current / trial 前缀取完整端点记录；current 加 `center_reverse` 与 `two_same_current_proposals` | `ow_saved_scope` 原字未改；新 baseline phase 不冒充端点 scope |

完整 58b6 源树也逐 payload 核同并扫描 `set_phase` AST。其它调用位于旧 `eg_load/eg_point`、旧 hard experiment、qualification、active / paired / gain 等独立入口。当前 W run 使用新的 `ow_inputs/ow_endpoint/ow_codec`，不调用这些旧实验入口。相关旧数值生成、provider、forward / reverse 源仍使用固定原路径。本报告没有把所有历史 entry 的字符串并入本次可达集，也没有宣称 Python 任意动态加载问题已由 AST 普遍解决。

`gc_capture.native` 保存的 payload 字段 `phase='returned'` 是 native 协议字段，不是 Store.set_phase；大写 `gc.J.*` / `gc.H_T.*` 等是 label，也不属于上述正则域。没有将这两类字段误修。

## 4. 源和正式 normal 闭合

完整源码 ZIP 300 成员均逐字等于 MF 指定源件，CRC 完整。完整 delivery manifest / ZIP 也逐件相等。三份安装 normal 的 `-c` 是同一完整冻结 installer 原字，stdin 精确等于对应 packet；两个 gzip 运输片复原后完整 EOF 等于 SOURCE_ORIGINALS.zip。

三个安装请求的完整 JSON 和 stdin 都小于 1 MiB。其余七份 observer / metadata / producer / saved normal 与 v1r1 对应 normal 比较，只有当前 namespace 与 MF SHA 改变；十个 operation key 互异。实际 host 仍是 desktop，未冒作 Colab 资格；CPU 1、nice 15、各阶段原内存/超时门保持。

所有 ROOT_REVIEW 模板的 bool 仍 false；source HANDOFF 的新 producer / 新 reader actual 均 null。完整 metadata 静核共 **1,926 项关系**。执行的唯一自编脚本是本包 `verify_revision_metadata.py`，只使用标准库读字节、JSON、AST、哈希、ZIP/GZIP 与有限字符串集合；没有导入任一项目模块。

## 5. 未闭合的实际范围

新 current observer、metadata final、真正 producer 和独立 saved consumer 仍由根端按正式 normal 执行。若下一路径出现旧来源缺件、数值域、typed shape、目标时序、资源或其他 ABI 失败，应保留该次真实失败并按具体原因处理；不得以本次 45 词静态枚举将其提前归为 PASS。

本轮只支持：已观察到的第一条 phase 大写 B 错误得到精确修复，所有本次有限可达 phase 和 packet 上下文与原保存协议相容；原科学目标和选择规则不变。
