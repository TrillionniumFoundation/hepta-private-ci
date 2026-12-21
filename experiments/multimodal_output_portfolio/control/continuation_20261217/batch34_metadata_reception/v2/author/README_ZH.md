# B34 Git 元数据接收 v2：原文缓存与独立失败记录

## 状态和原失败

这是完整静态执行包，作者执行次数为0。ROOT 是唯一接收器执行者；本包不执行旧Python、不重放v1、不运行项目/模型/H，也不修改ref。意向保存目录为 /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/batch34_git_js_reception_v2；当前仅保证不可变Git正文保存与完整回读，不声称本地文件已存在。

v1的正常回执原件保留为 da4a6a979e0e69b6812fb354f4d316dec8f2c3c4（1029 B，SHA256 5d96c12e50bd85ae671e35aa4b2ecfcefd1cb9b6347b08ee9da9b2334bdcf028）。它明确normal=false、receiver_calls=1、files=[]，没有增加正式覆盖。ROOT随后报告实际core返回“JS cooperative wall cap; CPU unmeasured”，failure publication也撞到同一work gate。该具体reason来自ROOT保存的运行返回及任务消息，不冒称1029B回执中存在未保存的reason字段。

旧101条路径的202次完整正常Git传输已经由ROOT完成。v2只使用该完整原文/后像缓存；缺少任一条则在进入接收器前停止，不自动补拉、不重跑旧作业。旧失败与Python0次状态不会因v2结果而改写。

## 三项实现变化

### 原文完整身份缓存

v1的rawRead缓存了text，却在每次缓存命中后仍调用pinText。v2每个逻辑路径第一次读取时完整算bytes/SHA256/Git并存入只读记录；该路径每次后续读取仍检查对应所有预期针、原READS身份和路径门。输入对象先快照为不可变字符串及固定针，缓存不是绕过外来内容检查的许可。

最终fresh=true后像分支完全不使用原文针缓存，逐路径对保留的第二次完整读取重新哈希。正常结果强制101个原文计算、101个独立后像计算和总30600096个原始输入字节，保持两个完整15300048B集合。source环与原Python INPUT的重复pinText改读刚已验证的READS条目；新control INPUT针也只算一次。

### 字节行拆分缓存

lines按完整不可变字符串缓存原有LF/CRLF/CR拆分结果，所有行尾和字节都保留。join及verifySlice仍原样：204个尝试、7个替代片段和4个context片段分别重新串接、算完整SHA；5个拒绝范围的替代整体哈希也不变。没有片段哈希缓存或显示信用放宽。

完整固定菜单调用lines 268次，即50次完整source长度、204次尝试、7次替代、4次context及3次元数据fixture调用。唯一文本至多56份，即50原源、4context及2fixture；重复正文可能更少。v2记录实际调用和计算次数，并验至多56次拆分。以上是固定源码循环的静态计数，不是运行耗时结果。

### 独立失败publication

正常工作和正常输出仍共享原30秒协作wall、400万check门。失败后不再调用已耗尽的need，而使用单独最多5秒、32项检查、128KiB详细失败文本的publication；失败文本及已完成正常前缀合计仍不得超过原8MiB总输出帽。

FAILURE保存原check数、phase、最后work检查/路径、已验证身份、读取字节及缓存计数。即便详细FAILURE因尺寸或自身publication时间门不能加入，core的外层失败返回仍带这些关键check/phase/reason字段，RUN将它们保存进新的ROOT回执。它不保证硬工具中断、进程终止或Git传输错误下完整publication；这些情况仍需ROOT对账原attempt和前缀，不能自动重试。

这5秒是新增且只供失败记录的显式预算，未用于继续原验证；正常工作的30秒不延长。仍未测CPU、未实施旧Python的15CPU/RLIMIT，也没有进程内存硬帽声明。Git网络等待在core协作时钟之外。

## 严格保持的谓词

原receive(spec)正文除了三类元数据变更外逐字保持：读取已经核验的source针；后像阶段标记、两个缓存计数断言及新结果schema；增加实际缓存计数。STATIC_PARITY逐字重建该完整函数验证没有其他变化。重复键/BigInt JSON解析器整块原字未改。

仍完整检查12636固定叶blob；50原源873201B/24146行；32作者payload；全部199完整显示、5零信用拒绝、7替代；4context与9partial notes的零新增信用；所有前置/候选集合及完整DD25树转换。历史B32正式1593/1595、作者冻结时B33 pending、ROOT后来正式B33 1643/1645均保留。1693/1695仍是待ROOT最终验收的候选，未声称全仓完成。

依赖计划39552B a39838a0e2255be88792fc5754f344e6b3dd8221、全部作者JSON与旧Python源/INPUT都是原对象。source差分11 hunks、49新增/26删除，完整正反应用逐字等于对应前后像；RUN和INPUT也各有精确差分。本作者只执行这些文本/元数据核对，未调用任何接收器。

## 具体执行与工作量

PROCESS.json给出完整functions_exec_bootstrap；ROOT读完source、INPUT、RUN、三个差分和此合同后可唯一执行。RUN使用新attempt/key，正常Git读取控制原件和旧失败，随后读取ROOT现有store中的 b34-git-js-independent-reception-v1:transport_files。它检查101路径、原固定针及两次正常全文读取标志，快照其字符串，之后由v2 core独立对两套完整内容重哈希。新请求不发起202次依赖网络读取。

一次正常执行的原始双遍哈希数据为30600096B，加新source/helper/INPUT/plan/旧失败准入共91554B，总读取记账30691650B，受原64MiB门。原文缓存省掉同一字符串在多处引用时的重复完整哈希，不省任何fresh后像或预期针比较。没有量测旧失败各阶段耗时，不能把冗余哈希声称为唯一根因，也不能提前保证新实现30秒必过。

正常输出仍是VERIFIED_UNIONS、READ_COVERAGE、INPUT_POSTIMAGES、RESULT、MANIFEST五件；失败可能只有FAILURE或部分正常前缀。RUN逐件normal create/fullfetch，并另保存有完整失败字段的ROOT_RECEIVER_ORIGINAL。内存state guard不是耐久锁；store丢失后必须先核已有Git原件，不能盲重放。正式覆盖与研究分支发布均继续由ROOT独立验收。
