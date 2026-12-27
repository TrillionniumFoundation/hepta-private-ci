# Hard-lower 双臂 live outer：独立源码审阅

## 结论：HOLD V1，两个具体阻断

本收据只绑定 `ndu_hard_lower_paired_runner_v1` 的 MF `04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b`。作者的173个payload、MF、174成员source ZIP与本机原件全部相同；92 Python只做AST/compile-only。没有导入候选，没有运行模型、codec、native、lower数学资格或新目标读取。

**当前V1不能直接作首次科学执行的准入依据。** B02会在前置来源检查阶段确定性拒绝；即使另行修复B02，B01仍使当前 `durable=True` ACK不满足所声明的持久化合同。它们不改变旧pure8成功或旧Joint/Direct实际历史。原V1与本次独立reader的第一次失败均保留。

| 编号 | 精确源码位置 | 事实与影响 | 最小独立修订 |
|---|---|---|---|
| B01 | `source/hl_io.py:71–79`；`hl_retention.py:54–58,111–149,203–210,251–262` | `write`为新文件做flush/file-fsync和完整读回，但没有同步其目录项；新evidence/四个子目录也无父目录同步。`_entry`随后直接给`durable=True`，seal报告与INDEX同样依赖此writer。当前进程能读回bytes，不等于已证明目录命名空间可恢复。旧`n4_retention.sync_directory`环节没有进入新CAS。 | 新版本保留create-only，明确同步新目录在其父目录中的条目；blob/entry/seal/INDEX成功发布须完成对应目录同步。任何目录同步错误须传播，不能给target-cache ACK。归档/最终receipt同样不能把未同步目录项称持久。数学、payload数、旧Store不变。 |
| B02 | `source/hl_admission.py:23–24,72–77`；`hl_io.py:150–155` | pure8的status/logs原件是平坦JSON；Joint/Direct四组status/logs是`content[0].text`工具封套。`normal`无条件使用`unwrap_tool`；pure8调用点没有content，会报`ValueError('One complete JSON text result')`，发生于任何新科学前。 | 按固定来源格式显式处理：旧Joint/Direct使用封套，pure8使用原平坦body。继续原SHA及相同job/terminal/两流门；不改原文件，不伪造工具封套，不用缺字段即成功的fallback。 |

B01为源码持久化语义缺口，本审阅没有模拟掉电。B02为固定原件与调用代码的直接判断，没有运行V1的admit_source。我方独立metadata reader初版也误统一要求封套，实际在pure8处`KeyError('content')`退出1；REQUEST/PROCESS/两流/失败报告均保留。`metadata_v2`只显式区分该来源格式，元数据核验退出0。没有修改作者V1，也没有使V1获得科学准入。

## 阅读与身份范围

全文读取十个新运行Python：hl_contract、hl_io、hl_admission、hl_retention、hl_cache、hl_reports、hl_arm、run_arm、finish_arm、run_pair，以及executor/prepare_install.py。依赖全文/限定片段与文档范围逐件列在SOURCE_READ_LIST.json；不能把92个AST当成92个模块的全文数学重新批准。

独立metadata v2结果：source ZIP626083B / `a74384b5b4ce8262afece88415585138912ea38b189e705b67867e9d86b8eaa7`，174成员全SHA/CRC/EOF/命名空间与本机原字相同，展开1776329B。旧base MF `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`的80payload、旧lower MF `2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479`的15payload全部相等。INHERITED_ORIGINS的131个来源路径本次均存在，逐个原字相等。

五个既有正常作业的status、完整stdout/stderr、job/exit/complete/durable、无retry/timeout/cancel均核同。Joint science/readback为1a2b8b1034e-49c7-7f0 / 1a2b8ba7b77-49c7-8bc；Direct为1a2b8ca3700-49c7-99e / 1a2b8d1841a-49c7-a14。pure8为1a2b9b2e7aa-49c7-1876，原ZIP97852B / `1f2d476947d86976cfc0362079a2914df60519b3029d1ae853d473a7e40b9d1c`全103成员核验；33请求/25返回/8预期拒绝，RESULT/PROCESS/receipt/source前后相符，没有重做求值。

本轮没有重新读取历史287MB Joint /197MB Direct大科学档；继承的是固定原独立读回准入和正常原件。此层与新两臂必须完成的全图/全归档读回分开。

## 调用图与目标门

run_pair先核本包与两层旧MF、历史原件、根的真实publication/review、原环境、输出唯一性和真实free-disk，才按Joint math→Joint reader→Direct math→Direct reader串行。Direct仅在Joint完整source/typed/archive准入后收到FROZEN_LOWER_EXPORT；这是BEFORE时冻结的lower定义与起点字，不是Joint更新后参数。

每臂各自建inputs、checkpoint、BEFORE、AFTER四个新Recorder。输入限定ordinal2/3、P18_08/P31_06。这两行已曝光；当前seal后读取旧export不表示未曝光/前瞻评估。新wrapper没有N7/future target路由。

每个full seal核48bundles/192payload，Direct核32/128。Retention._payload_readback从保存的完整emission图取回每个frame/packet/row/key和四模态bytes，核全部长度/SHA，先保存seal报告才把proof放入receipt。ExposedTargets核当前phase/run、unique generation、192/128proof后才读旧三export；旧load_exports保存raw/parsed返回后，核旧源/档/独立reader/标签/掩码/law。第二次cache使用无新文件IO。旧Direct128门未伪装成full192，新consumer有独立名称和binding。

以上顺序在当前文件可见性层成立，durable ACK受B01阻断。修复不能仅改字段名字而保留未闭合的目标放行语义。该路径不打开新private descriptor/payload，不重做目标codec。

## 起点、费用、独立Direct与数学ABI

saved_checkpoint.load要求独立空Recorder，完整读58-array /7039982B NPZ，SHA `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7`。23个base块与kernel逐字比较，三相owner全恢复并核identity，再返回预选B2 shared。port.start_words进一步锁base/shared actuator/critic/kernel四身份及本次BEFORE十一块原字。此BEFORE是新更新起点，不能误称历史B2未训练baseline。

Direct独立恢复同起点并求自己的固定mask15梯度，不复用Joint梯度/AFTER权重；只有八个生成块可动，drive/critic三块零方向且词冻结。Joint可动十一块。双方一次固定1/16步长、原block max-abs归一/盒投影。相同起点/生成器容量不等于相同活动控制块或计算耗用。两目标图仍不同：Joint递归NDU，Direct每行lower减static15费后context CE。

原price与每行copy费通过原mm4_fees固定，保留Fraction，未要求不同row费用值相等。hard/lower使用同候选输出、同条件law与原各层费用。hard_and_lower_preferences逐F64 word核coefficients/weights/increments，并要求原hard whole_box全通过；require_same_preferences核更新前后八个实际step的coefficient/event/current-fee words。旧权重未变没有替代此门；也不形成全IEEE图证明。

新lower返回plain dict；LiveTape、native process/handle不序列化。原forward的_step_record/provider与pullback完整投影先保存。lower定义的JSON tuple恢复限于原admit_direct_export声明位置，before_words经显式JSON投影比较。未发现已知tuple/list错配的复现。

hard BEFORE/AFTER完整返回及负gain保留。pointwise lower≤hard、ordinary分支、共同盒仍可能合法拒绝实际新运行，不能预填通过。两臂最后核全部128个BEFORE static payload身份和static15 CE原F64字。报告分别列同external CE比较、递归NDU对Direct静态比较，没有称两函数相同。

## 源码计数

这些是成功路径的静态分解，不是新实际账。已核原调用点及四个空Recorder接线。

| 项目 | 独立分解 | 总数 |
|---|---|---:|
| 每臂inputs | 两行各4public read+1packet admit+4decoder callbacks+4embedding read+4promote；加1owner read+1members+23arrays+1restore+5kernel |65|
| 每臂checkpoint |1NPZ+1members+58arrays+1restore|61|
| 每次full |每行root6+common8+critic/policy2+static16×13+paid8×23+paid emission8×13+text checks2=514；两行1028+target1+hard48×9+objectives2×6+aggregate18|1491|
| 每次Direct |每行root6+common8+static16×13=222；两行444+target1+hard32×9+context16|749|
| 两臂Recorder |2×(65+61)+2×1491+2×749|4732|
| Joint native |hard BEFORE/AFTER各8LIN；lower BEFORE/AFTER各8LIN；lower BEFORE8VJP|32LIN/8VJP|
| native回调 |HELLO+32LIN+8VJP+QUIT=42命令；84wire+64scalar+16reverse+2worker_start+1terminal|167，stderr另计|
| lower provider/inner |Joint18×2+Direct2×2；每provider五数学调用|40/200|
| 新硬输出 |Joint2×48+Direct2×32 bundles，四模态|160bundles/640payload|
| 原codec decode |硬生成/评分2×640，加每臂public8|1296|

NativeClient constructor的start/HELLO是真实进程调用，不能因后续phase零而称native未开始。Direct分支不构造NativeClient。原codec inner callbacks已在Recorder数中；native/lower/旧export IO/retention另列，未重复加入1491/749。

## 独立reader、失败与资源

finish_arm不调用admitted_classes、restore_live、Encoder或数值算子；复用固定GraphView的inert校验，逐blob/全图/数组字/alias/每个seal读回。array C/F恢复由原GraphView._pool_value承担，新raw pool的C-order存储未抹去逻辑node中的order。大端点只validate/比较原词，不materialize第二份整个模型；小型返回及seal/旧export投影才materialize。完整evidence membership及独立重数与INDEX联合核验。

math失败仍计划运行reader保留原前缀；math_passed保持false，未完成成功矩阵不会被填成实际。math输出ZIP_STORED封存，逐成员EOF/CRC/SHA，再由父重核whole ZIP SHA。父control档不重复装大math archive；最后receipt必须联合两臂、reader与control archive成功。保留primary和cleanup错误；容量/ENOSPC/强制终止不能保证所有cleanup仍可补写，缺失不能PASS。

资源继承未发现过早降低hard-limit：父CPU soft90/hard1250、AS soft512MiB/hard2GiB；只有最后Direct reader已fork后才将父hard降到120/512MiB。每个math为2GiB、CPU1150/1200；reader2GiB、CPU600/650；native128MiB、CPU20/25。normal模板单CPU、3GiB cgroup、3800s；父3700s总墙钟扣去已耗和封口余量，四子进程串行，不承诺每个同时用尽上限。全部是未实测上限。

12GiB free-space在模型前通过shutil.disk_usage(output)真实检查，不是磁盘独占预留。每臂evidence2GiB+metadata32MiB、完整stored ZIP2.25GiB，加每reader24MiB journal/32MiB metadata及父控制余量，总封存上界低于12GiB；原大模型输入不复制。运行仍需根对当前外部文件、环境、磁盘和normal资源做实证准入。

installer只做固定source ZIP成员/路径/SHA/CRC/EOF、安装器自身pin、create-only写入/逐字读回、92 AST/compile-only。没有import候选、调用pure8、native、codec或模型。source-only安装不是科学准入。

## 修版条件与本次操作账

作者应保留V1/HANDOFF/ZIP/本次HOLD；新身份只修B01/B02及root/key/MF元数据，没有理由扩大数学矩阵、阈值、预算、费用或Direct菜单。接回修订后审精确diff与旧原件不变。若根授权纯基础设施检查，可覆盖目录sync失败不出ACK、pure8平坦body与旧四封套正确解析；不能借此重跑pure8或模型。

本次执行只有本目录的独立metadata脚本：首版exit1保留，第二版exit0；均限55s、CPU40/45s、512MiB，仅stdlib哈希/ZIP/原JSON/AST操作。完整PROCESS/两流和精确reader-only差分在包中。第二版已完成source174成员、旧pure103成员及五normal复核；没有运行被审源码、数学函数、模型、codec、native、新target、H或Git。

**最终决定：HOLD V1。** 在全文新十源+installer、明确继承片段及元数据范围内，B01/B02之外没有发现其他确定执行/计数/数学ABI阻断。这不是未来实际成功、正收益或泛化声明。
