# DS 完整 saved consumer 与安装修订：独立源码审阅

## 1. 结论与身份

**结论：在本报告明确的源级范围内，未发现尚未关闭的确定必修源码阻断。可进入 root 的完整来源、实际资源与正式输入准入；这不是安装、producer 或 saved reader 的实际 PASS。**

本结论只绑定以下冻结字节：

| 对象 | 完整身份 |
| --- | --- |
| 源目录 | `ndu_root/dynamic_share_forward_v1` |
| SOURCE_MANIFEST.json | 150,030 B；`bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758` |
| SOURCE_ORIGINALS.zip | 8,319,381 B；`c0d1c322a69952b826dec3baa3602cb4739cbd4f363fbf71b43a428bc5c43e8f` |
| 源码完整成员 | 764 个 payload 加 MF，共 765 个 ZIP 成员；282 个 Python AST |
| 源码 gzip | 2,387,922 B；`464f99d008f4e3d197680fa36e8a5fab0bebe3e214d2074dfb02aa99c9dfb4ed` |
| 作者 HANDOFF | 11,561 B；`6a153a9890343d5da91ea8eeafcc99da7ae006ae36f40c229d4a08055f3d07a0` |

审阅目录内 `provenance/SOURCE_ORIGINALS.zip` 与 `readset/source/` 保存上述全部原字。`provenance/delivery/` 保留本轮首次捕获的完整 formal normal、stdin packet、六片运输及作者交接；后续作者的运输摘要、措辞勘误另外保存，不覆盖首次读本。所有 reviewed 项目源码保持不动。

新 DS 的 installation、producer、reader、动态收益及 root 最终授权均仍为 `null` 或未决。旧 segmented 安装的 180 秒真实失败、新 DS 旧四片草稿不足、原 outer 条件审阅及其未完成的物理 reader 边界全部保留。没有把旧 parent 的实际、旧 source review 或本次 2,323 项静态关系检查转成新运行成功。

## 2. 审阅覆盖，不混淆完整库存与全文语义

本次完整阅读了 **26 个新 saved 模块、两个新 metadata 控制入口，以及有实质变化的完整安装器**。它们在 `READSET.json` 中逐件列出原路径、完整长度、SHA256、阅读类型和原字副本。完整读集 ZIP 将相同字节与必要原始接口读本一起封存。

| 完整新增语义范围 | 模块 |
| --- | --- |
| actual/source/normal/入口 | `dsr_run`、`dsr_normal`、`dsr_baseline`、`dsr_sources`、`dsr_origin`、`dsr_external`、`dsr_contract` |
| 完整物理档与 storage | `dsr_archive`、`dsr_storage`、`dsr_storage_contract` |
| typed/CAS/ACK/前缀 | `dsr_retained`、`dsr_limits` |
| 当前状态与完整物理/ActiveStep | `dsr_current`、`dsr_calls`、`dsr_ledger`、`dsr_prefix`、`dsr_physics`、`dsr_active` |
| 普通端点与 codec/关闭 | `dsr_projection`、`dsr_ordinary_generation`、`dsr_ordinary_reverse`、`dsr_codec`、`dsr_endpoint`、`dsr_lifecycle`、`dsr_counts`、`dsr_pipeline` |
| 新外层入口 | `controls/ds_make_saved_metadata.py`、`controls/ds_stage_reader_originals.py`、`controls/ds_install_source.py` |

此前独立 outer 已全文读的 19 个模块中，18 个逐字相同；只有安装器变更。当前 `dsr_segmented_reader.py` 也属于此前已读的外层原字范围。不能把“所有 26 个新 saved 模块”理解为相对先前整目录字节快照都不存在：先前整目录捕获时已有若干作者未完成草稿，但旧独立报告未批准这些语义。本轮对这 26 个最终模块都重新完整阅读，而不是只凭其在旧目录出现就继承通过。

619 个 parent 文件及 19 个 root-owned 核心逐字比对通过。19 个核心的完整数学资格仍引用 root 原审阅，不冒充本轮独立新做全部数学推导；其中 `ds_recording` 的原作者关系也没有被改写为本人独立审自己的代码。本轮为 ABI 连接重读了当前节点、transition、generation、codec、endpoint、experiment、source 配置等支持正文，以及原 `am_step`、`modal_recording`、W projection、W saved source/scope/pipeline 与父 reader I/O。完整清单明确区分“本次全文”“本次边界/字节”“此前全文沿用”。

`VERIFY_METADATA.py` 仅使用标准库读取文件、ZIP/gzip、AST 和白名单 literal 表达式；没有导入或调用任何被审项目。其实际输出 `METADATA_VERIFICATION.json` 记录 2,323 项通过关系：765 成员完整 CRC/EOF/原字、全部 MF payload、619 父件、19 根核心、16 normal、六片恢复、资源字典、root false/null 以及静态 saved 导入闭包。它解析到 68 个从 `dsr_run` 可达的 saved 本地模块；作者库存的计数口径不替代这一可达集合。该数量不是 68 个继承模块均重新全文语义审阅的声明。

## 3. 两个旧外层阻断的关闭方式

### 3.1 六片运输

旧四片上限 2 MiB 小于新源码 gzip。当前合同明确六片、每片最多 512 KiB、合计最多 3 MiB。实际六片长度为：

`524288, 524288, 524288, 524288, 290770, 0`。

每份 stage stdin 都是完整 UTF-8 JSON，最大 703,854 B；完整 normal 文件最大 721,006 B。独立解码全部 base64 后逐片 pin 相同，拼接正好恢复 2,387,922 B gzip，完整解压得到上述 8,319,381 B ZIP，没有丢尾、额外成员或不完整 EOF。空第六片仍是明确的实际空字节对象和空 SHA，而非省略阶段。

作者另外保存了运输摘要勘误：空片连续流 offset 应是 EOF 2,387,922，而容量槽起点是 2,621,440；正式 packet/normal/片本身从未变。初版字段 `whole_install_stdin_max` 混用 normal 文件长度也仅是摘要命名问题；本轮核的是实际 stdin 字节。这些勘误不产生新源码身份。

### 3.2 新安装钟和耐久边界

完整 `ds_install_source.py` 与七份安装 normal 逐字连接。新安装为 work 600、close 120、absolute 720、normal 780 秒；CPU 300/360 秒，AS 512 MiB，normal memory 768 MiB。与旧 180 秒失败是不同任务、不同合同，不续接旧时钟、不把新预算冒称旧任务通过。

stage0 要求新 HOME/DATA 任务根不存在，核两父目录及 placement link；所有新文件 O_EXCL。每文件 fsync、显式 0444、完整回读；目录在完整写入后逐一 fsync，最后核完整 source namespace、ZIP、六片与合约。来源 ZIP/展开/成员帽仍分别 16 MiB/32 MiB/2049，不以减少 source 凑过时钟。close 硬退出只保证此前已经耐久的前缀，600 秒不是文件系统完成性定理。实际安装仍要以真实 terminal/receipt/完整返回和 source readback 为准。

## 4. 当前状态、实际物理及四头接口

consumer 的 endpoint 显式固定字符串 `current`；不把先前 W reader 的 `endpoint=True` 或 trial 路由直接搬入新 DS。

`dsr_prefix` 把每行 root/common 的 16 个真实调用接回实际输入、initial、state words、readout/head、四个 common actuator、common raw 和 gain parent。两行实际投影的全 H/mask、8 个 Linear/pool 的请求/返回、F32→F64 promotion、6144 字节 raw/unit 配对与原 ticket 都被连接；固定 W 的全部原字来自已准入 B，不使用旧 autograd 图，也没有 shared-W backward。

`dsr_current` 独立恢复完整 gain-parent/node seal：四数组形状分别 `(1,8),(1,8,40),(1,8,8),(1,8)`；四模态 raw/output 完整形状为 `(64,257),(3072,),(16000,),(12288,)`。完整 current/cache/raw/output、origin、history、cash、entry、remaining flows/resets 与 physical ticks 都属于节点身份，不允许把任意当前节点当 root。

`dsr_physics` 对每个合法父节点读取四份实际原 kernel signal，按 T,A,I,V 的 project indices `(0,2,1,3)` 和 templates `(1,2,1,2)` 连接；原 body、owner.drive_raw、完整 features、encoded 以及两个时钟词均连接到真实上游。两个时钟通过独立 RNE 关系核，不能仅接受报告中的 depth。联合 law 与每份原 probability_plus 的完整词相连。

每一份额、每个 16 原子都核四个严格整数符号；四份真实 signed drive 的请求/返回完整连接，同一 held 向量是明确 T,A,I,V 顺序的四次 RN64 乘法和左折叠求和，包括零份额乘法。之后核 16 次 `q.step` 的每个立即前驱、固定 body、held 输入、完整返回与最后 composition。没有重新执行 actor、kernel、q.step 或物理模型。

`dsr_active` 与原完整 `am_step.py` 的前向 ABI 相符：mask15、四个 project gains、duration1、四候选全部执行；文本 first4×94，numeric 为各自完整 missing；父 raw、candidate raw、delta、scaled、selected、activated 及非选取 carry 都保留。原 exp/expm1/tanh 的保存返回参加连接，但这不是原 primitive 误差界或真实 hard codec 导数资格。

reset 专门核同一 W 的原 root physical、重新 composition 的当前 cache、原 owner/body、当前 raw/output 逐字 carry、predecessor/history 以及 reset ACK；它不补回 cash、entry、flow ticks 或物理 horizon。所有已建节点与 child map 都按完整插入顺序和合法动作闭合；没有额外节点、漏分支或不使用的 physics/signal/reset。

## 5. 精确有限图和计数边界

本实验不是任意两步 portfolio 全图。源内限制为：root 仅 U warm-up；仅在首层原子 0 或 15 后提供第二次 U/TA/IV 或 reset；禁止 root reset。每行最多 211 节点、5 个 signal parents、13 个 flow-action contexts、208 个完整 physical branches、3328 次 q.step、832 个 active candidates、2 次 reset。两行动态最多 422 节点。

独立 reader 再核普通回归的 18 节点、256 q.step、16 active candidates、72 payload。整次上界是 440 节点、6912 q.step、1680 active candidates、1760 payload。共同前缀 4 roots/16 common actuators；CAS unique candidate 上限另计这些前缀，不用 1680 的物理调用数错误替代 unique 图帽。

唯一 native worker 保留普通回归的 HELLO1、LINEARIZE8、VJP8、QUIT1，即 18 commands/8 contexts；完整五列原反向仍保留。DS exposure 本身没有 dynamic reverse、shared-W VJP、proposals、更新或 adoption。独立结果不因 ordinary VJP 存在而声称已经实现动态控制训练。

## 6. Retained、codec、双 seal 和目标关系

新的 Retained 读取完整 catalog、所有 capture、CAS、dense/stencil 和 typed graph。压缩 CAS 的 SHA/长度、解压 EOF 与原长度/SHA 都核，WordArray 和完整 class registry 数据依赖存在且由 MF 绑定。ACK 按 exact 六字段、phase、run identity、sequence、SHA、label 与已发生原 entry 对应，embedded ACK 必须指向此前记录；本 DS 没有把 CP 故意坏 ACK 的特殊豁免直接沿用。

三个完整 readback sidecar 各自有确定 phase/tag/文件，分别为 dynamic pre-target、ordinary pre-target 和最终 `fixed_w_dynamic` 前缀。完整 prefix 原件不会塞回小结构帽；所有 graph、stencil、dense、原报表序号及 namespace 都核。全局 ordinary request-return 配对还拒绝成功档内任何科学 failure 前缀。

`dsr_codec` 核固定94头词、完整文本 carry、四份 payload 的全原字、所有 serialize/decode/visible/compose 嵌套调用和已保存质量表。动态生成 seal 与普通 seal 必须都先于唯一 target fence/release；之后三份实际 export raw bytes 和 parsed value 完整相连。`parsed_return` 没有被虚构一个原接口不存在的 pin 字段。

目标函数保持原 paid-J ordinary 回归与新静态 outer request risk 的区别。目标历史已经暴露的事实被保留；本源码不制造“重新盲测”声明。reader 的整数质量和 interval 关系核不是重新调用目标函数、codec、native 或模型。

root-owned `dsr_value/rules/witness/words` 使用上述实际图；其自身 policy 的 children 决定 own-policy lower，最优 envelope 另列。九组静态请求的 upper 不被静态 selected-own upper 替代；严格动态收益需要 dynamic own lower 越过全部静态上界并满足可达 share witness。重叠区间保持 UNKNOWN，不写下降或精确 argmax。当前 source review 没有任何新 gain 数值。

## 7. source、normal、metadata 与实际 success 条件

`dsr_sources` 先核新 source 全 ZIP/MF，再核五个完整不变 parent；新 source identity 没有覆盖父全局。完整 private505 物理目录必须与原58b6 lock 同字，原 B binding 的 logical root 不变，只按明确 relocation 建 effective physical root。A、F、R、native、checkpoint、原 target/fees 和 current environment 仍需各自实际来源链，不把新目录地址当来源证明。

独立静态导入闭包在三个 saved 根内完整解析，未发现缺模块或缺 `CLASS_REGISTRY.json`。没有通过 import producer 来做 source verification，也没有全局改写父 profile/hash/deadline。完整源码起止、loaded saved module paths、全部 staged inputs 和 segmented parts 在关闭时再次核验；source-after 或 part-after 失败使整次失败。

`ds_stage_reader_originals` 要先完整读取四份正常请求原件和 1–64 个 origins，再向新 `reader_originals_v1` create-only 写入；每件最多16 MiB，总计最多68件。原档、sourceZIP、两片及其 manifest/report/receipt 直接引用原路径，不重组第三份完整 ZIP。输入路径不能预先写成尚未存在的 stage 目的路径。

`ds_make_saved_metadata` 的 draft 只有在实际 producer receipt 和输入 stage 成功后才建立；final 只接受确切 root review 的六个 bool 及 passed 改为 true，其他字段不变。producer 的11项 root flags 与 reader 所核列表完全相同；当前 source templates 全 false，未来 actual/source/archive pins 全 null。

normal reader 要求同一 actual job 的 request/start/status/logs，完整 argv/env keys/host/cwd/executable/key、exit0、durable complete、无截断和 no retry。stdout 原字解析后必须与完整 receipt 相同；stderr 原字同样保存，不要求凭空为空。原H封套必须按这个明确解析合同交付：若服务外包装还有 `response.value` 等额外层，应由 root 保全完整原封套并原字提取唯一 content text；不能用 JS 数值重新序列化 u64，也不能把摘要当正式原 normal。

## 8. 两片档、预算与失败关闭

当前冻结资源字典逐字段静态解析与 producer/saved 模板完全相等。producer 和 saved reader 均为 work14400+close1800、absolute16200、normal16500、CPU15300/16200、AS8 GiB、normal10 GiB；这不是宣称最大输入一定可在时限/内存内完成。

producer logical archive 是普通 single-disk ZIP_STORED 的虚拟连续流；DATA part00 最多35 GiB，HOME part01 最多16 GiB，整体51 GiB。物理 manifest 的 pin 与 logicalZIP pin 分开；即使第二片为空也必须存在并核完整 token。完整 logical SHA、22/98字节尾、local header/CD、所有成员CRC/EOF、manifest/part前后稳定性都保留。没有借压缩减少原数据、没有第三份重组档。

storage 验证连接实际 volume dev/uid/0600/parts token、nonrefundable write reservation、前后 high-water、RESOURCE_BEFORE/RESOURCE_CLOSE 和完整report。HOME96 GiB、DATA36 GiB+256 MiB 是两个独立实际门，不相加 free，不借旧任务 free 样本。4 KiB 文件系统开销模型、没有外部竞争等容量前提保持显式条件；没有把逻辑帽称为物理 peak 或独占保证。

reader 自身 output3 GiB、own ZIP3 GiB+16 MiB、free7 GiB，单输入成员256 MiB、完整输入900256成员/51 GiB；结果达到任何帽即失败，不裁原件。报告每64行批量耐久，不宣称尚在内存的未满批在硬截止时可恢复。异常链保留主错误、已完成批及 secondary close 错误；archive/source/input 任何关闭失败均阻止最终 passed。

本包 formal normal 全部是 desktop，没有把旧 Colab CPU600 profile 当作这条14400秒工作链的正式云资格。若以后换运行平台，需要独立具体载体与实际资源合同；现有 source review 不授予新平台权限。

## 9. 真正入场所需的最小条件

1. root 完整审阅本次 source/28新增与安装 delta，分别决定 producer11旗标和 reader6旗标；本报告不代填它们。
2. 六 stage +新安装实际完成，全部765成员/source mode及完整 sourceZIP readback 准入；任何旧 partial 或旧失败不能冒作当前安装。
3. COPY_LEGACY 在新 DS 物理目录完整取得原505件，未覆盖旧源；指定 donor、A/F/R/原 B/target/native/env 的实际原件全 pin 仍存在且通过源中原门。
4. 新 current observer 满足真实两盘、内存和环境条件；完成新 metadata 的 exact binding/normal。旧样本不替代当前准入，也没有自动重试授权。
5. producer 实际完整终态、source-after、所有prefix/whole two-part archive和receipt产生后，再按四normal/完整origins stage、draft、root review、final 顺序进入新 saved reader。reader success 另需完整 whole logical读取、所有语义和自身关闭通过。

这些是源码已经要求而尚未获得的新实际事实，不是新的额外批准流程。本次没有确定 must-fix，只有已独立保存的三项非运行语义勘误（16原子措辞、空片offset、stdin摘要字段）；也没有将 reader 完整源码误写成当前已经通过物理读回。

## 10. 实际执行账目与报告保全

本次执行仅为自身标准库 byte/ZIP/gzip/AST/literal 审计脚本及报告打包。项目 import/项目函数/producer/reader/model/native/codec/H/Git/ref 均为0。没有生成新的科学候选或当前 actual 结论。

`READSET.json`、`METADATA_VERIFICATION.json`、完整原字读集、初次及后续摘要勘误、旧peer和准确差分均随本报告保全。报告中的通过限定为所述静态关系，不是全仓语义审计，也不证明新图的质量改进、连续单纯形最优、在线无目标推理、IEEE导数或 primitive统一误差界。
