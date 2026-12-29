# strict136 saved-reader V4：独立最小差分审阅

## 结论与精确范围

**ADMIT_SOURCE_ONLY_EVENT_ABI_DELTA。** 在本次限定源审和元数据核对范围内，没有发现仍需修订的确定阻断。此结论允许根线程接续其独占的实际 reader 准入和运行；它不是 V4 reader 已运行或已成功的证明。

本次审阅只读作者冻结包、其 V3 父包、原成功 producer 的已保存 JSON/字词及小型失败原件。没有导入或调用候选 reader、Selected/GraphView、strict_n2、mapper、exp/log/cubic、模型、native、target 或 H；没有写 Git tree/ref。新写文件全部属于本独立 peer。

| 身份 | 完整字节 / SHA256 |
|---|---|
| V3 SOURCE_MANIFEST | 17,370 / `45ca41d2c510bb2ded9435d88dcf920987a932170f103d596e17737a6b8b753e` |
| V4 SOURCE_MANIFEST | 19,871 / `e882570eda2fc29c124bf0b97661d36b25bc2e55f1c8505ef07a4c343b9bcd50` |
| V4 SOURCE_ORIGINALS.zip | 750,827 / `d22caccd223b32134622e369b629d244e352d2d69acc361cf49b6d12b2ccfd36` |
| 最小源差分 | 6,115 / `35948c7624b80d93e584260564e54cc35cdee90bb8ac4e531cac2940ecfef16b` |

来源根是 `repo_audit/samepoint58_strict_saved_reader_v4`。同行原始核对结果保存在本包 `metadata/INDEPENDENT_METADATA.json`，包括全部文件身份、17 项 AST/compile-only、逐项 115 关系、八事件词及 144 个实际 readset pins。

## 1. 唯一执行语义修订是恢复真实 event ABI

`source/sr_mapping.py` 的 event expected 字典原来把三个保存字写在 `rho`、`kappa`、`amplitude` 键下。原 `literal58._row` 实际产物及 `strict_n2.contract.event` 的完整字段集合一直使用 `rho_f64_le`、`kappa_f64_le`、`amplitude_f64_le`。

V4 将字典推导的 `k` 改为 `k+'_f64_le'`。本同行独立验证：把这唯一字串替换应用于完整 V3 `sr_mapping.py`，结果与 V4 文件逐字相同。因此不是仅凭作者 patch 说明判断差分。

紧随其后的 `e == expected` 完整相等门未改。其全部后续合取也未改，包括四原标签、native request/return phase、actual row/root/action、两个子节点与 gross atoms、terminal/current 费用、400 state 字、conditioning digest、原 step、child/fee/feature 字、sequence 顺序。四个 H 的原 event-log、eta4、normalized 标志及 probability-plus 字仍逐项核对；没有从 q/p 重新制造 H 的 log law。

八个实际事件来自两行各四 mode，native request 序号分别为 2122、2130、2138、2146、2291、2299、2307、2315。对实际保存 JSON 直接取词后：八个旧键字典全部不相等；八个新键完整字典全部相等。词值、source entry SHA、原标签与序号没有更换。

这关闭的是 reader 自己的 expected 字段名错误。原 82bccdbe producer、58b6 同点源、f3148 数学核与原输入没有因此改变；也不把 V3 的实际失败改记为成功。

## 2. 115 项元数据关系的独立范围

同行重新从本地已有的 `root_strict_literal_execution_v1/actual_archive_contents` 读取原 FILE_MANIFEST、selected readback、generated input/map、71 callback token 和所需 CAS JSON。每个使用的原字都与既有 descriptor 对齐；zlib 仅用于取回原 JSON/array word bytes，并检查长度、SHA、EOF。

此元数据脚本不导入作者的诊断脚本或 reader，也不构造原数据类。它只投影 list/tuple 为 JSON 序列以定位字段、保留 F64 十六进制词、比较原 Fraction 字串，未进行任何 CE/C0 算术或别名语义重审。115 项的名称、顺序与全部布尔结果，与作者冻结报告逐项一致：

| 类别 | 数量 | 核对内容 |
|---|---:|---|
| 两行节点序 | 2 | Stop 和四 mode 的两侧节点顺序 |
| 八 event × 八主关系 | 64 | 完整字、标签/phase、row/root/action、child atoms、费用、400 state、conditioning/step、child/fee/feature/sequence |
| 八 event × 四 H 关系 | 32 | 保存 event-log、eta、归一化标志、数组 shape/order、probability-plus |
| 来源身份关系 | 17 | 12 个 binding 字段、完整 dict 相等、comparison family、root review、source-before、packet 顺序 |
| **总计** | **115** | 全部通过；144 项 readset pin 逐字一致 |

其中 source binding 的 fee/utility/data/cohort/target-release SHA 均由已存在保存结构再次编码取得，未重算效用值。这个结果不能代替未来 V4 的 156 个完整 typed graph / alias 检查，也不能代替旧 99 MB point 或完整 F 档的上游独立准入。

**非阻断文案 P01：** `REVISION4_ZH.md` 写“完整13字段新问题 binding”，实际 `expected` binding 是 12 个字段。第 13 个相关检查是完整 dict 相等，此外还有四个身份检查，故本包及源码的 115 总数正确。建议发表时注明这一计数措辞；无需为此修改冻结源码或重跑任何科学。

## 3. 后续合取与七关闭条件没有削弱

`sr_origin.py`、`sr_normal.py`、`sr_io.py`、`sr_selected.py`、`sr_tree.py`、`sr_trace.py`、`sr_words.py` 及 typed/inert 层全部与 V3 逐字相同。本次完整重读 origin、normal、I/O 与 ENTRY，确认以下接口仍在原位置。

原 point 的 `point.original_success_and_retention_close` 七项合取仍为：

1. `oldprocess.error is None`；
2. `preservation_errors == []`；
3. `passed_before_archive is True`；
4. `native_complete is True`；
5. `work_expired is False`；
6. `close.full_readback.passed is True`；
7. close 的 index bytes/SHA 与原 INDEX descriptor 完整一致。

V3 已修正的 before/after 不同 schema 来源连接保持原字：原 58b6 全 manifest、hardGC 子树与嵌套四 manifest、实际 08d556 provider 全 map、17 算法/helper/pin 与两个 desktop 边界，仍分别核对，不恢复错误的整对象 before==after 断言。七项原 root review flags 仍全部要求 True，并保留 global-first-run=null / new-targets=false 的界限。

V4 自身最终 `passed` 七项也未变：工作 passed、answer 存在、主 error 为空、closing_errors 为空、未 work-expired、archive_result 存在、没有未 ACK 前缀文件。完整正常流的 success0、非 timeout/cancel、audit/durable/full-output、两流字节/offset/EOF/seen/stored/SHA 关系没有放松。

目标释放之前的 18 bundles / 72 payload 和完整 readback ACK 顺序保持。48 CE / 8 C0 / 136 ACK / 六 context 保存关系核全部原字；没有删除未来执行中可能继续拒绝的条件。

## 4. 版本隔离、全文件闭包和资源

独立全字核得 V3 97 个 payload 全部仍在；V4 有 111 payload，加 manifest 为 112 ZIP 成员。90 父件同字，7 件修改，14 件新增。7 修改是 ENTRY、contract、mapping、两个 controls，以及 PROTOCOL/README。17 个 `.py` 全 AST+compile-only 成功，无 warning；没有执行其 module body。

五个变更 Python 中，除 mapping 的字段后缀外，另四件只把 v3 的 profile/key/root/output/schema 换成 v4。独立重建 unified patch 与作者 6,115 B 最小 patch 逐字相同。完整 ZIP 的 namespace、每成员 SHA/CRC/EOF 和本地 frozen 字节全部相同。

新 root 为 `/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-Q192-readback-29c21622-v4`，key 为 `ndu-samepoint58-Q192-saved-record-29c21622-v4`，输出为 `first_saved_v4`。六份 actual producer 输入、source pin、archive pin 与原数学来源未变。

资源仍为 work600 / closing120 / absolute720 / normal780 秒，CPU240/300，AS1.5GiB，normal2GiB，copy48MiB、own ZIP64MiB、read1GiB、单成员16MiB、展开32MiB，source installer 120秒、2MiB stdin/展开、128成员。当前 installer stdin 1,003,555 B，111 payload 加 MF 为112，展开1,380,900 B，均在原限制内。未据源审保证机器能在这些预算内完成。

工作 SIGALRM 先武装唯一 `min(entry+720, close_start+120)` 截止再抛出；关闭截止直接 `_exit(124)`。ENTRY 在 stdout flush 前后仍检查同一 budget，之后直接 `_exit`，未提前取消 timer。硬退出、CPU/存储失败只保证已经耐久保存的前缀，不承诺完整失败 ZIP 或 receipt。

## 5. 本同行自身原件与失败记录

第一次同行元数据脚本将原 scalar token 误写为仅有 `f64` 的 dict；原 `saved_graph.py` 明确为 `{f64, display}`，因此本地脚本在首次投影停止。完整 stdout/stderr 与该脚本已原字保留。本同行另存 `peer_only_metadata_v2.py`，只更正这一元数据 schema，再完成上述 115 项。它不是候选实际失败，也未修改作者包。

作者 V3 实际 `1a2beb1629f-49c7-d652` 的四份小原件已原字保全。V3 失败 archive 的完整 descriptor 保留，但本片没有再次下载或重读该远端完整失败 ZIP，不据 descriptor 声称完成全档审计。

本同行还原并保存完整 V4 源 ZIP、两个 MF、最小 patch、作者诊断与本地 metadata 结果，便于独立复查。所有 actual V4 字段保持未运行语义。后续如根完成实际 reader，应另发 actual 收据，不能回写本源级结论。

## 6. 与三角归因的边界

本片不读取或计算新 A/B/C 值，也不提前指定三臂差异主因。归因 outer 已独立冻结；hybrid 只是同一保存表上的归因量，不能变为可部署策略或真实新模型端点。待根取得全部实际角点及严格区间后，才按不重叠区间判断 terminal 内容项、控制/状态项与算术参照项；条件伴随仍不能自动升级为硬 codec 的完整导数。
