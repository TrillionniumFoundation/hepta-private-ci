# 新 KL 实验独立数组审计：待审协议 V1

## 1. 状态和作用范围

本包只准备源码、有限新资格和一次只读审计协议。交付时只做文件写入、文本阅读、AST 和 SHA/大小元数据处理；没有 import 本包模块，没有执行资格、审计、模型或求解器，没有打开 CAPSULE_DATA.bin、新科学数组或旧 V3 NPZ。后续由根线程全文审阅并单独派发。此文不构成执行授权。

审计对象是已经完成的新 KL 实验。完整实验可以是科学门失败的负结果；“独立审计通过”仅表示证据、精确检查与原记录一致，不等于候选成功。未完成、丢件、未知终态的归档拒绝准入，保留实际部分计数，不补跑科学。

复用三个原字节核心，身份见 REUSED_SOURCE_IDENTITIES.json：

| 文件 | SHA256 | 用途 |
|---|---|---|
| npz_reader.py | 2c19d6244ecd6d1b9970b4deb052053c4270004727cdf501724c131a96da04d2 | 原 NPY/NPZ 解码；不调用旧 22-member outer_zip |
| f32_exact.py | 0ddf729de6acf7ff4dad8db5c977c39a7c6ffabaa736a21cfdc1e525a9783d04 | 精确 F32 整数单位、差值、范数 |
| wire_process_cleanup_v2.py | 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2 | owned child 的 wait4、终止和有界回收 |

不重跑这些文件的旧资格套件。新资格只针对本次新增的封装、字段接口及点态 Q 公式。

## 2. 输入、源码与身份

实际 request 必须绑定本包 source freeze、根已审 actual.py 和 source ZIP 的确切身份，以及七个只读文件：新 RESULTS_ARCHIVE.zip、生产端 OPERATOR_RESULT.json、科学 SOURCE_FREEZE.json、SCIENTIFIC_PROTOCOL.json、CAPSULE.json、CAPSULE_DATA.bin、RETENTION_TEXTS_V1.json。actual.py 和 source ZIP 各≤262144 B。未来身份不猜测；REQUEST_TEMPLATE_V1.json 的 PENDING/null 会被准入拒绝。

固定 capsule JSON：92818 B / 6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923；binary：26296 B / de23f8c17c26b7106183dba4110c37f463654532dacfbc55ded68e7cfb8ccdce；文本：3079 B / ee27508a9bf432dfa451ad00ed9348456c8eacb59778e203fb19903ef5b37af4；协议：5391 B / 123faef385f1a7fbd88cd5c372b767aa7cbba84cd094296482136f4cabdeade4。audit_contract 固定九份科学模块 SHA，并检查科学 freeze 与这些输入、父 checkpoint、旧输入和旧候选来源一致。

所有请求路径必须绝对、路径字符串互异，叶子 symlink 拒绝；JSON 拒绝重复 key 和非有限数。每个文件有独立上限；前读与结束后的 hash-only 再读核身份。旧原科学归档 d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484 被显式禁止成为新归档输入。它只作为 capsule 已有来源元数据，不读取或重建。

## 3. 七个新 NPZ /21 个 NPY

外层≤32 members、32252300 B。核生产端完整 inventory、ARCHIVE_CONTENTS.json 及每个原字节 SHA。ZIP_STORED，拒绝重复名、路径跳转、前缀/尾随字节、ZIP64、分卷、压缩、data descriptor、extra、comment；逐项核 local/central header。metadata（含日志、事件和 inventory）合计≤1572864 B，七个 NPZ 合计≤30671862 B。漏件不能当作零工作。

| NPZ | N | 三个 NPY |
|---|---:|---|
| PARENT_NEW32、V3_NEW32、KL_NEW32 | 各32 | call_ids (N,) int64；hidden (N,128) F32；logits (N,50304) F32 |
| KL_TEACHER | 12 | 同上 |
| KL_PROTECT | 32 | 同上 |
| KL_FREE | 4–12 | 同上，按实际停止长度 |
| KL_PATCH | 3行 | row_ids (3,) int64；rows、original_rows 各 (3,128) F32 |

每个 NPZ 先做新布局检查，再调用旧 npz_reader.npz 一次。成功实际审计为 **7 次 NPZ 解码、21 次 NPY 解码、7 次额外 ZIP 布局检查、21 次 header 视图检查**；不把两次 ZipFile 构建合称一次。NPY 必须 v1、little-endian、C-order，含 magic 的 header 总长≤128 B；shape/dtype/payload bytes/SHA 与来源绑定记录精确一致。

capsule 另作八段 raw views：row_ids、target_hidden、protect_hidden、parent_rows、v3_rows、target_native_edited、v3_teacher_edited、protect_native_edited。逐段核 offset、shape、dtype、SHA 和最终末端26296，有限 F32 扫描单列；不是 NPZ/NPY 解码。旧 V3 的范数只保留既有引用，不重新计算。

## 4. 阶段与跨记录闭环

顺序固定 parent_new32→v3_new32→kl_teacher→kl_protect→kl_free→kl_new32，global call_id 从1连续。实际 row 的 input IDs、长度、stage/label、invocation/returned/validated、无 cache、hidden/logit SHA 与 NPY 逐行绑定。FORWARD_EVENTS 每调用恰好 started/returned 两条，和完整记录一致。

新32文本/ID来自已保存 RETENTION_INPUTS；不重跑 tokenizer。核固定文本、资产身份、ID合法、和旧44及彼此不重复，S 为实际新32输入 token 总数，位置上限450+3S≤6594。保留 C2 的三 key 接口：write_json 返回 {path,bytes,sha256}，先核 path=RETENTION_INPUTS.json，不能和两 key identity 直接比较。新32用于比较，不用于再拟合、选择 λ 或候选门。

旧12 teacher/32保护及四个三 token 目标/EOS=0由固定 capsule 绑定。调用总数144–152，实际 free 停止长度另核；各阶段、outer/inner ledger、tokenizer、load 计数一致。OUTPUT_MANIFEST、patch manifest、construction、已存 patch、archived bootstrap 和 outer receipt 全部交叉绑定。候选在新输出前固定的论据是已审源码与已绑定记录，不把 metadata 当硬件远程认证。

完整76-field父状态、两次 head install 状态、恢复状态与 capsule 比较属于**来源绑定的生产端观测**；本包没有全模型 tensor 原件，不能称独立重新哈希全部物理权重。

## 5. 原生 F32 精确门

所有保存 hidden/logit 有限；平台必须 little-endian。旧核心按2^-149整数单位处理全部有限 F32，包含次正规数与 signed zero，不用 F64 近似替代门槛。

新32：parent→V3、parent→KL各32对，共64对；完整 hidden 原字节相同，除(0,2502,4797)外的50301个 logit 原字节相同，再用旧 full-pair scan 核变化位数、最大差、1/5000和 argmax。两类比较分别计量。

旧44：新 hidden 与 capsule 行直接比原字节并核行 SHA；新 outside 全原字节求 SHA，与旧固定 SHA 比较。旧完整 logits 不在本输入内，不能声称重新取得旧全行逐字节比较。三编辑行的旧 F32 值来自 capsule，差值精确；保护门仍为≤1/5000且 argmax不变。32个点仍只是原拟合保护点，不冒称 iid heldout。

teacher：目标对全词表最大竞争者 margin≥1，同时核“其余编辑行+outside最大值”的压缩竞争者相等。目标变化不套保护门。argmax ties取最小 token index；±0数值相等，bit变化另计。

greedy：每个 prompt 后只接上一实际 argmax；第一个 EOS 停，最多3步；逐项复核实际 prefix、target、argmax、margin、是否提前EOS、是否完整目标含EOS。实际 prefix 落在已缓存 teacher 集时，再核原hidden/outside并比同一新 KL teacher 的完整 hidden/logit。若分歧，不强套错误的旧hidden；分歧行只核其实际有限全行与真实生成链，且完整目标门据实失败。

patch：固定三 row_ids，original_rows 与 capsule parent_rows 原字节一致；仅新的384坐标逐项求精确平方范数，与 construction 的规范有理数一致。0新候选/0forward/0optimizer/0旧NPZ。

## 6. 点态 Q/振幅界与近似统计

outside字节不变后，三个原生logit差为d，另补outside=0，Q=I3−11ᵀ/4：

\[
KL(parent\|candidate)\le osc(d,0)^2/8\le d^TQd/4\le\|d\|^2/4.
\]

整数单位差u对应Q上界[4Σu²−(Σu)²]/[16·2^298]；振幅上界[max(0,u)−min(0,u)]²/[8·2^298]。64对新比较各求一次，attempted/returned单列，核三个界的方向。不调用exp/log；只给这些保存有限logits的精确实数softmax点态上界，不外推总体/序列KL、其他前缀、知识保持或最优性。

生产端 approximate_KL 原记录保留并显式标“未独立重算的F64测量”；不是准入条件，不能有 real_softmax_error_enclosure。严格点态界与近似统计分列。

## 7. 进程、预算和失败保全

唯一child：python -I -B；1 CPU affinity；nice≥15；AS512MiB；CPU60s soft/65s hard；FSIZE2MiB；NOFILE64；CORE0。wall90s后最多旧helper的5s cleanup。晚观察终态也拒绝预算内成功。完整child CPU/RSS由该PID的wait4给出；终态未知则完整值null，已观察reaped量另列；不能由kill或文件存在推定完成。create-only目录、唯一dispatch、不自动retry。

actual child在数据读前安装读路径和两输出文件白名单，拒绝socket/process。独立peer指出ZIP的cp437惰性加载问题：只显式预载encodings.cp437，不开放整个stdlib目录；新增控制在首个ZipFile前真正安装guard。qualification模式只能写CONTROLS.json，actual默认仅AUDIT_PRIVATE/AUDIT_PUBLIC。可信串行Python前提明确，不是恶意代码安全沙箱。

输入开始读一次，结束后仅hash-only再读，不二解数组。read_bound返回字节总量≤128MiB；小metadata读取另计。外层member、NPY member、capsule段、F32坐标各有独立计数，不能加总冒充物理磁盘IO。失败保留attempted/returned/validated/inspected；底层未返回的部分IO不能推为零。

child private≤2MiB、public≤256KiB；父日志各≤256KiB、dispatch≤64KiB，工件返回读取累计≤3MiB；receipt≤512KiB。写失败不覆盖部分文件，只尝试一次完整stdout fallback。child self cost是完整wait4的子集，不重复加；生产端 fetch/science/parent及历史unknown获取成本原记录单列，不作为本审计新测量或物理网络成本。

## 8. 八组有限新资格计划（尚未执行）

| 顺序 | 新边界 |
|---:|---|
| 1 profile | 实际child限额、-I/-B、单核、nice |
| 2 path_identity | 三key身份；缺path、错path、错SHA拒绝 |
| 3 request_pins | 固定capsule；旧archive、别名、bool字节数拒绝 |
| 4 partial_record_counter | 第2 record失败保留inspected=2；5B文件成功/大小拒绝与返回字节 |
| 5 outer_shell | 先安装真实guard，再首个ZIP；新7文件外壳、错SHA/截断/压缩/缺件拒绝，里面占位载荷不解NPZ |
| 6 new_npz_layout | 一个新20B合成载荷NPZ/3NPY接旧parser；压缩/版本/截断拒绝 |
| 7 three_row_geometry | 手算相反编辑、三行同移、signedzero的三个精确界 |
| 8 greedy_chain | 实际链/提前EOS/三步无EOS/错prefix/额外调用 |

当前源码计划30次具名helper入口（11返回、19预期拒绝），不是已执行结果。只一个全新微型NPZ/3NPY，旧suite不重跑。无真实数据、模型或新物理通信。资格的全部cost独立记账；任何失败保留，修订另版，不将再次执行冒充首次。

## 9. 根线程准入后的命令形状

源码freeze为SOURCE_REVIEW_MANIFEST_V1.json。先唯一新资格，合格后根另填实际request并唯一只读audit；本阶段两条均未执行。freeze/request/out使用绝对路径；输出目录必须全新。

```text
python -I -B operator_kl_audit.py --mode qualification --freeze <source freeze> --freeze-sha256 <SHA> --out <new qualification directory>
python -I -B operator_kl_audit.py --mode actual --freeze <source freeze> --freeze-sha256 <SHA> --request <new request.json> --request-sha256 <SHA> --out <new actual directory>
```
