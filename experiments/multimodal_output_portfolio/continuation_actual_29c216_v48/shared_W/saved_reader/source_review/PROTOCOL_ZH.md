# 三臂 TRIAL 独立保存数据读回协议 V1

## 准入对象和实施状态

本包只消费 `data/ARMS.json` 中三份已完成的 TRIAL 原归档。每臂的生产源、工作根、请求 key、实际 ZIP 大小、完整 SHA、成员数和预期原 decision 均独立固定。生产源和原实验没有修改。源码作者未运行本 reader，没有重新执行模型、目标、codec、N2、C0、CE、Linear、Pool、VJP、QP 或梯度。

作者只执行过三次 `controls/MAKE_INPUT.py` 的本地元数据序列化；其输入是根保存的完整 normal/receipt/RESULT/binding 和 ARCHIVE_REPORT 的真实 file_info 原件。三份 input 内嵌四 normal 原字节的 Base64，不把内层 JSON 的 u64 经 JavaScript Number 往返。报告的 body 和三份大 ZIP 尚未由作者读取；未来根运行本包时才完整读取。来源清单见 `metadata/ACTUAL_INPUT_ORIGINALS.json`，三 input 和全部 27 份小原件随本包保存。

本包的未来实际运行、独立 readback 成功与质量结论都为 `null`，不能用源码封存替代实际读回。

## 入口及外部边界

安装器只创建新的 `ndu-shared-W-trial-readback-29c21622-v1` 目录，核完整 ZIP、SOURCE_MANIFEST、所有源码成员并做 AST，不导入 reader。三条已经填好的 normal 请求位于交付目录的 `NORMAL_{EQUAL,JPRIORITY,NDU_ONLY}_REQUEST.json`。每条调用 `ENTRY.py`，只读该臂生产目录，写独立新输出根；任何失败后不更换 key 重试或覆盖输出。

入口先保存自身 argv、input、生产小原件和四 normal 封套。实际 START 的 root 包装是 `{request,response}`，本包保留外壳并核其中 request，随后读 canonical `job.id`。仅在权威 normal 已 `succeeded`、exit 0、双流完整 EOF 且 durable、没有 timeout/cancel/error/truncation 后继续。完整 stdout 必须解析为原 receipt；非空 stderr 原字保存，不筛除、不冒称零 stderr 门。

旧 PROJECT 是明确的已验依赖：读 TRIAL 中保留的 root review、所有原 provenance 字节、PROJECT 四 normal、独立 PROJECT reader 四 normal/RESULT/receipt 和其原 input。输入 SHA 把实际 PROJECT RESULT、W、两张 ticket 与已经成功的独立 reader 绑定。本包不再执行 PROJECT、重求两行梯度之和、重新构造 proposal，也不第二次读取 PROJECT 或旧 point 的全部大归档。旧 F、58b6 point、十 R、原 native 资格和旧目标导出的首次完整准入仍由这些真实保存原件和根 review 给出；不能把该边界写成它们在此再次全验。

## 全归档和全 typed 读回

1. 完整读当前 TRIAL ZIP，固定 whole SHA/size，核稳定文件 inode token、无前缀或尾注、严格相对成员名、唯一 namespace、无目录/链接/加密项、ZIP_STORED。逐成员读取到 EOF，核 CRC、长度、SHA，并与完整原 ARCHIVE_REPORT 逐项比较。
2. public namespace 必须恰为 REQUEST、原 BINDING、SOURCE_BEFORE/AFTER、DISK_BEFORE、ADMISSION、RESULT、RETENTION_CLOSE、PROCESS。核生产源自身和 F=08d556 / R=3e7cd4 的原 source inventory、原资源与请求。这里核的是保存的生产 source 扫描，不另扫描现在可能搬迁的生产源码目录。
3. 完整核 INDEX、所有 CAS 压缩字/解压 EOF/原始 SHA、每个原 external stencil、dense tuple、每条 entry、每条原 comparison。每个 typed 图独立验证节点、数组形状、字节池、类型注册、引用和 alias；stencil 仅作为完整已验原图及原引用使用，不调用 producer 构造器。
4. 比较全部原 `complete_readback` / `RETENTION_CLOSE`，完整 namespace 无漏件。所有属于当前 run 的嵌入 ACK 必须绑定原 sequence、phase、SHA，且严格先于其消费者。历史 ACK 不改写成当前 ACK。跨 capture 只比较保存值和显式身份，不宣称跨 capture Python 对象别名相等。

## 新 candidate 到真实新 endpoint

`trial_origin.py` 核原完整 PROJECT RESULT、1572864 字节 W、两张新 cached projection ticket、旧 F 祖先和 actual input SHA。ticket 的 raw/unit F32 与 F64 embedding 做严格格式提升字节比较，不重做投影。分别核新 embedding 被真正 root input 和 initial-state 两条路径消费。旧八份 observed 原字、完整 checkpoint 的 58 数组、固定 downstream owner、原 native binary/资格、原 2042 字节 NDU 环境被读回；不把另一个 963 字节 fresh observation 当它。

`trial_generation.py` 核两行各九个实际节点：Stop 加四动作的正负事件；完整 raw/output、state、ownership 和原 ACK。每行仍有 16 tick 的每个 paid child。固定费用来自已保存旧 point 两行，与新 `gc.fixed_fee_contract` 完整相等。

每个 TRIAL 只有一个新 N2 endpoint，18 bundle / 72 payload。`endpoint='before'` 是这个新 normal 的首次合法封存标签，不表示重用了旧 baseline 输出。逐 bundle 核完整新四数组确实进入原 compose 请求，全部原 payload SHA、emitted/decoded/visible 返回和原 Recorder ledger 都保留。独立核 pre-target typed prefix 覆盖 sequence 1 至 seal 前全部已完成 capture；完整 seal 之后才允许三份旧导出 body 的 request/raw/parsed 返回，然后才是 18 份真实 hard reward。没有重新读取目标文件、重新执行 Levenshtein 或评分。

五个原 hard-return 值的保存关系是 `joint=(mean(per_modality)+min(per_modality))/2`，用 Fraction 仅核该现存代数关系。四个质量分量必须是原 Fraction，不能从旧 scalar joint 反推四 H。

## 原 NDU / 四 H / 决策链

`trial_native.py` 消费 39 个原 callback：worker start request/return、10 个 command request/return、8 个 C0 scalar request/return、terminal。核 HELLO + 8 LINEARIZE + QUIT、完整 wire bytes、序号与摘要、DENY_ALL、同一个 qualified binary、HELLO covariance profile。每个 C0 的完整 400 state words、事件 p/q/increments、实际 children 和费用词必须接到本次新行；原 native primal 返回词逐字段接原 C0 step。没有 VJP、native 重发或 cubic/tanh/sqrt 重求值。

`trial_objective.py` 核全部 47 CE cell / 94 个原 raw/zero CE 返回。每个 cell 的 values/logs/request、两个原返回、posterior/prior、cell return 和 phase 顺序完全关联。J 保持原 raw log-law CE；四 H 保持同图 gross quality 的 normalized CE。仅重新核保存 wrapper 的减法与精确词比较：normalized=raw−zero；terminal fee 在 C0 前、current fee 在 C0 后、dynamic prefix 在动作值外、critic 在 action CE 后，context 仍用原词。它没有重新执行 exp/log/softmax/CE/隐式根。

最后两行、五列的 complete scalar、graph index、actual-objective ACK 和 public RESULT 必须完全同源。旧 baseline 的五词来自 58b6 已保存 point；新五词来自此 TRIAL 的新 context 返回。

| arm | 原规则 | 已保存 producer decision，仅供未来 reader 核对 |
|---|---|---|
| Equal | J 严格上升，四 H 均不低于固定初始值 | HOLD_ENDPOINT_COMPARISON |
| Jpriority | J 严格上升，四 H 均不低于固定初始值 | HOLD_ENDPOINT_COMPARISON |
| NDU-only | J 严格上升；四 H 仅完整报告 | ACCEPT_IMPLEMENTED_WORD_ENDPOINT |

门是 `Fraction.from_float` 对原 binary64 词的精确差，不是严格实数 NDU 区间。NDU-only 不导入其它臂的四 H 门。selected W 必须按该臂原规则选择原 baseline W 或原 trial W；`external_adoption=false` 保持。两行开发数据和旧目标已曝光，不称 holdout。reader PASS 也不授权外部模型采纳。

## 覆盖的固定计数与限制

独立按保存 label 和 wire 聚合：1 N2、2 row / 2 initialization、8 common actuator、16 active child/candidate、256 physical tick、18 readout/head pairs、16 feature /16 event-law、2 critic /2 policy、18 terminal、47 CE /94 raw CE、8 event-log、10 native command /8 context /39 callback、18 hard bundle /18 hard reward、72 serialize /152 decode /144 visible、1 target release。所有梯度、FD、新 proposal、VJP、foundation、autograd 计数为零。public observed 的八 decode 与 codec ledger 的 144 decode 分账；不以 152 冒称新的 payload。

完整 typed 验证说明原保存数据内部结构和已声明因果边一致。它不逐运算证明全部 producer IEEE 算术、不重验模型或 oracle、不认证连续 generator Jacobian、不把原 F64 点值上升升级为 exact-word-real recursive utility 上升。两类结果必须继续区分。

## 失败与输出

任何错误保留已完成、已 fsync 的 reader 原件和具体 traceback；常规关闭时归档这些完整已确认文件，并写非成功 receipt。到绝对硬截止或 CPU 硬限仅保证既有 durable prefix，不能许诺完整 ZIP/receipt。结果只能由此次完整入口真实完成后出现。原三份生产 ZIP 始终只读保留，reader 不重复包装其目标/大 CAS 字节；输出保存完整原 member inventory、验证报告、消费的 public/normal/upstream 小原件及独立因果结果。
