# ordinary hard-J / shared-W 独立源码审阅

**结论：`ADMIT_CONDITIONAL_SOURCE_ONLY`。在本报告明示的完整新逻辑与继承接口审阅范围内，没有发现剩余确定必改项。** 两项封前缺口已在最终源码中关闭；这不是 actual producer / reader PASS，也不是根审 flags。

最终对象为 `runtime_hia/ordinary_hard_J_shared_W_v1/source_package`，manifest **47,523 B / `3e094393092f333ec6449897cf3ba979f36269c00cfc6471a2b538ce5956beb5`**；完整源码 ZIP **2,656,704 B / `33f592fd6102eaa81acf1e84f4e08dc55be446d6be0c1c01c74f1b0cdc489a77`**。271 payload / 272 ZIP 成员 / 141 AST 已独立逐字核对；187 项继承映射中183项全字相同、4项只有 private relative-import 改动，不称187项全字相同。

审阅者没有导入项目模块，没有运行 producer、reader、模型、codec、native、梯度或新数学函数；未调用 H，未修改候选源码、旧结果或 Git refs。唯一实际执行是本报告附带的本地标准库文件、ZIP、JSON、AST、normal 与继承关系核验。新科学和 reader 的实际结果均保持 null。

## 1. 问题与本包实际改变的对象

本实验从旧 ordinary-B 已实际通过的 after 端点出发，固定原 94 类文本 head、旧 checkpoint、事件 kernel、目标和费用，只更新 `language_model.embedding_projection.weight` 的一份 768×512 F32 权重。旧 B 的结果提供起点回归，不提供新 W 的科学结果。新 current 与两个候选各自需要真实八次 projection、两行 N2、普通 hard codec、原 paid J，最多三个完整端点。源码没有承诺训练成功或外部采用。

完整共享参数矩阵的梯度来自当前端点原五列 reverse 中的 J 列，经两条实际 embedding 输入链返回，再对同一个 Torch Parameter 的八个 projection/pool 输出作一次 VJP。两个步长 1/512、1/8192 都从同一 current W、同一 J bar、同一预声明 proxy 构造；第二候选不是第一候选的继续优化。

此梯度是原保存平滑 surrogate / 固定硬质量词条件下的提案方向。它不是普通 argmax codec 的处处导数，也没有被证明是理想实数全模型梯度。最终资格仍由真实新 hard-codec 的 paid J 词严格改善决定。四模态 H 完整报告，不充当本 profile 的接受地板。

## 2. 实际阅读和继承边界

已全文读取新 producer、saved reader 关系核、外层入口和四个控制模块，另读模板、资源、执行顺序、两份 codec/target 差分及来源映射。独立对照了原 `gc_forward`、`gc_objective`、`gc_capture`、`natural400_kernel` 和 native ABI 的相关全文/函数；逐项核对了新接口如何调用原数值块。

`PREFREEZE_ACTIVE_READSET.json` 列出 46 个直接 Python 文件的完整字节、SHA、行数和 AST 定义；它是元数据清单，不代表每个继承工具都被重新数学证明。三个 `CLASS_REGISTRY.json` 的实际 import-time 路径均存在且可解析。`DRAFT_METADATA_CHECK.json` 和 `DRAFT_SAVED_INHERITANCE_CHECK.json` 区分逐字继承、仅命名导入调整与真正新逻辑。先前由审阅者编写的环境转换与保存关系模块，本轮只作为明示继承物核其身份，不能把本次工作包装成对自己旧源码的新增独立证明。

本轮没有重跑旧 B、旧 F、原 source installer 或任何 reader，也没有把目录扫描称为全仓语义审计。外部 F/V6/A/58b6 环境路径能否在未来实际运行时仍存在且保持原字，由新实际 source/environment/normal 门决定。

## 3. 两项封前问题与已读修正

### 3.1 新任务根目录的耐久屏障

草稿 stage0 的文件、stage 和任务根都 fsync，但新 ROOT 在其父目录中的条目没有相应屏障。修正后，stage0 在发布前补 `sync(ROOT.parent)`，并保留原 O_EXCL、file fsync、stage/root fsync 和完整文件读回。它没有覆盖任何旧源或追加隐式重试。

### 3.2 physics 概率词到 native C0 的来源桥

草稿 reader 能核 native conditioning/raw weights/step 内部相等，但尚未显式证明该概率来自本端点两支真实 physics signal。修正后按 endpoint、row 取得八个完整 `gc.complete_physics`，通过 child 的 `physical_identity` 接回对应 parent/mode/sign；两支 actor 词和 kernel source 相等，完整 F64(1,) probability 数组逐字相同，再接到 conditioning 的 probability/raw-weight 词及 scalar step 的 p、1−p。

独立对照原源确认：`gc.complete_row_index` 确有 `kernel_source_id`；`physical_child` 保存完整 actor 与 SignalStep；kernel 的实际支持界为 [1/16,15/16]。新 reader 没有重新执行 sigmoid、event law 或 native。所有原 wire、conditioning digest、full400、step、VJP handle 和返回词检查仍保留。

上述两项是静审发现和封前修正，不是已发生的实际运行失败；作者的变量遮蔽修正另在其原记录中保留。最终 MF 已包含这两项已读字节，46 个直接 Python 的封前阅读 pins 与最终包全部相等。

## 4. current 回归与新端点的严格分离

`ow_baseline` 完整读取旧 B 归档的 SHA、ZIP/CRC/EOF 和所需原图，接回已实际独立 reader 及根准入的固定原件。`ow_fcache` 完整消费两个旧 F 的 frame/ticket、H、mask 和原 W，再对新 W 做真实 projection，不复用旧 embedding 作为候选输出。

current 的 18 个硬 bundle、72 payload、五个目标词必须逐项重现旧 B after；固定 head 本身也是原已选择 head 的完整身份。这一回归只作用于 current。trial 的新 projection、state/raw/cache、hard 输出和 J 可以改变，reader 不强迫它们与旧 B 的输出、费用之外的动态量或目标词相同。相同参数 owner、checkpoint、kernel、fee policy、目标 cohort 等真正不变项仍逐源核验。

每个端点先完成 18 bundle / 72 payload 的完整 seal 与 typed readback，再记录该端点的旧 target release。三个已暴露 target export 只在 current 首次装入，后续端点复用同一不可变值并另核 generation seal。代码明确不恢复历史盲性、不称新 holdout，也不把 report descriptor 当目标正文已经读过的证据。

## 5. 共享 W 方向、落点与 6144 词门

八输出共用一份 Parameter，原 393216 个坐标形状不变。current 五列 reverse 的两份 J embedding cotangent 带本行来源 ACK、真实 input tape 和上游 context 权重；没有另除以 2。F64 cotangent 显式落至原 F32 ABI，再进行一次真正共享 W 的 Torch VJP；state-dependent preference 链保留原 `full_state` 路径一次。

两个候选在任何 trial 被评价前均由同一 W/bar 生成。每坐标执行原 F32→F64、dyadic step、RN64 加法、RN32 落点；独立 reader 使用原整数词规则核这些落点和 96 个完整 block 的精确点积。零梯度、零实际位移或非正点积形成明确不合格候选；非有限词是失败，不被静默略过。

每个可投影候选重新取得八个 768 维 unit 输出，共 6144 个词。坐标信任门是保存词精确差的绝对值不超过 1/1024；每个 768 维向量的相应平方和上界与原约束一致。它限制输入漂移，不保证 hard 文本不变、H 改善或全模型稳定。通过此门后才进行该 trial 的完整硬输出 N2。

最终以实际 F64 词解释为有理数比较 J。当前端点是显式候选；只有严格正改善可以更新；两个改善值相等时选较小步长 1/8192。任何整体失败不能删掉失败槽后冒作完整比较。外部 owner adoption 始终另列 false。

## 6. paid J、原费用与 native ABI

新 head 只改变普通文本输出的固定 94 类偏置，其他模态与真实流输出的关系仍由完整 bundle 检查。硬评分来自原 target law；硬 joint、H_T/H_I/H_A/H_V 的五值来源没有交换。原 J 的 raw CE、零返回项和 H 的归一化含义保留，未把原目标改成新偏好或另一模型。

原 terminal 费用在 C0 child 内，current fee 在 C0 外，dynamic fee 在相应上层，critic 在原 CE 后；reader 按实际保存值和费用记录核关系，不调用 exp/log/cubic/native 或重算质量。固定 head 增量费用为该原 profile 的声明费用，不表示硬件计算免费。

唯一 native worker 的顺序为 HELLO，current 的 8 LIN，current 的 8 VJP，随后每个实际完整 trial 的 8 LIN，最后 QUIT。23 字段 `native_primal` 原本是排序 tuple of pairs，reader 仅建立 lookup view，保留原 typed 对象，未再犯 tuple 当 dict 的 ABI 错误。8 个 reverse handle 各消费一次，wire request/return 全字、digest、authority、stdout 总长、终止及 context 数均核。

概率词到两支 physics 的新桥、完整400 parent state、原 h=1 reference clock、children/current fee、preference features、J action cotangent、native VJP return 全部逐来源关联。h=1 并非 wall time 或 16 tick 的真实时长。保存关系通过不会升级为对 native 数值算法的独立全域证明。

## 7. 独立复核的有限计数

设 p 为做过新 projection 的候选数，e 为通过漂移门后完整评价的候选数，则 0≤e≤p≤2，n=1+e。源码 producer 计数与 saved reader 独立 label 聚合分别实现同一合同。

| 项目 | 完整成功分支计数 | 最大值 |
|---|---:|---:|
| N2 / row | n / 2n | 3 / 6 |
| real children / physical ticks | 16n / 256n | 48 / 768 |
| hard bundle / payload serialize | 18n / 72n | 54 / 216 |
| decode / visible | 144n+8 / 144n | 440 / 432 |
| CE / raw+zero CE | 47n / 94n | 141 / 282 |
| projection linear / pool | 8(1+p) / 8(1+p) | 24 / 24 |
| shared W J VJP | 1 | 1 |
| native commands / contexts | 18+8e / 8n | 34 / 24 |
| native VJP / callbacks | 8 / (71+32e) | 8 / 135 |
| predeclared proposals / input gates | 2 / p | 2 / 2 |
| original target body loads / release returns | 3 / n | 3 / 3 |

current reverse 另有原 16 active center、80 active-raw/readout/physical pullback、40 common-raw/event pullback、10 root-readout/input/initial/critic；trial 不做 reverse。计数是原函数返回与 native 命令的有限合同，不是机器指令数或性能保证。

## 8. 完整保存读回与失败范围

reader 完整检查 own source ZIP/manifest、producer source before/after、原 normal、整个 producer ZIP/member/CRC/EOF、typed graphs、CAS 原字、别名、六个固定 stencil、逐 ACK 顺序和关闭清单；private baseline decoder 使用独立命名空间，三个注册表作为真实数据依赖同包存在。来源 schema、key、argv、env、stdout/receipt 和 process success 不从摘要字段推导。

reader 在纯保存图上核 proposal 落点、6144 词门、hard 五值、CE/费用链、native callbacks、当前/候选 owner、完整两槽选择和全部计数。它不 import producer/Torch，不重新执行模型、codec、hard score、native 或原 NDU。完整 archive 读取与所有数学运算重证明是不同范围。

科学外层的工作超时先固定 absolute close deadline，closing handler 为硬退出；完整错误、已保存 prefix、native abort、retention close/source_after 和归档失败分别记录。若 configure 或输出初始化前失败，只有真实 normal 的错误输出可用，不能宣称已有完整 producer archive。硬截止也只保证已有持久前缀，不保证未完成的新结果一定能封完。

saved reader 是成功 producer 的完整语义验收入口，保留自身失败 prefix；不能因这种设计将任意失败 producer 解释为科学成功。

## 9. normal、资源与云边界

新 producer 和 reader 各用固定 create-only 输出与独立 key。metadata draft 的九个 producer flags、五个 reader flags 均为 false；final builder 只接根另存的实际 review 原字，不自签通过、不调用 science。若工具外层含 fulfilled/Promise 封套，应保全封套并逐字抽取唯一文本，不能重序列化含 u64 的原 normal。

科学工作 3600 秒、关闭 900 秒、绝对 4500 秒、normal 4800 秒；CPU 4200/4500、AS 3GiB、normal memory 4GiB、nice15、单个当时允许 CPU、各线程环境1、离线模型变量。工作需要64GiB free；输出/evidence/archive、成员/文件/typed cap均明确。native worker20/25 CPU、128MiB、单命令5秒/累计I/O60秒，全部命令仍受外层上限。

reader 同工作/关闭/normal时间和 AS，要求5GiB free、2GiB自身输出，producer archive cap25GiB、member128MiB、最多200768成员。安装180+60/normal300、observer60+15/normal120、metadata120+30/normal180另有 CPU/AS。上限不构成该机器当前资源已足或在期限内必完成的证明。

当前正式 profile 明确是原 desktop。既有私有 CPU600 Colab 的时限/内存及8MiB输入门不匹配本实验，旧 B93MB归档也不能直接塞入；Kaggle现有总输入64MiB同样不足。历史云观察不等于当前云可用/授权；迁移必须是独立资源合同和新可审来源，不能只换 host 字段。旧云 failures/unknown 不因本包而消失。

## 10. 最终身份、normal 与结论边界

`STATIC_FINAL_VERIFICATION.json` 与 `VERIFY_FROZEN_METADATA.py` 保留本次独立核验的可复核原件：271 个 payload 全 SHA/字节，272 ZIP 成员 CRC/EOF，141 个 AST，183 项全字继承与4项 import-only AST逆变换，13项 saved来源映射（7全字、6适配），14项明确父适配，三份 import-time registry，以及完整28成员 delivery ZIP。没有通过 import 来执行候选代码。

两份 stage stdin 分别820096 B、80284 B，install stdin863 B，全部≤1MiB；两二进制运输段614400/59540 B拼为673940 B gzip，严格 EOF 解封后与2656704 B源码 ZIP逐字相同。三份安装 normal 的 `-c` 脚本同9281 B installer，`stdin` 字段同完整 packet，没有 stdin_text 接口错名。10份 normal/template 的 key 相互不同、MF完全相同，producer/reader仍保留其必填输入的 null；final metadata不自签根flags。

新 installer SHA为 `507bc3233f068b4ee66aeeb2181d5d12d6cd74305c484ee7b855c39c4e6e0fb7`；新 native 保存关系核 SHA为 `abf589bc5de3036a8799f1fa6fe5ebd274b0e9729d70c0a87daa73656277fc18`。两项封前修正的身份可直接与最终MF比较。

本次 metadata verifier 首次运行把继承映射中的4个适配件误当全字旧 pin，触发本地断言；核读该表的独立 `original` 字段后修正了本审阅脚本的读取规则，最终核验全部通过。候选包未修改，也没有项目执行失败被隐藏或重分类。

必须继续分别成立的门是根对完整源及输入的最终review、当前环境与资源、真实normal、完整科学终态、新独立saved reader，以及任何外部采用。root review模板的九项producer flags与五项reader flags仍为false。条件性源码准入不填任何科学PASS，不证明候选必然改善、不证明全局最优，也不保证所设资源内一定完成。
