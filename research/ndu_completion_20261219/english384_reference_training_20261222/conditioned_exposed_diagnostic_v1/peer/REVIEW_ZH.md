# English384 已曝光保存数据诊断：独立限定源码审阅

## 结论与范围

对最终 DELIVERY_INDEX `2b320d1099f4daca6e7382d85b88e586539f016c`（27,632 B，SHA256 `e77affd986b3961cfd4922d9ccb583c2511e7080016eedf6c22e7d3df7957424`）所列诊断入口、两件新消费/诊断核心及其受影响冻结、请求、预算和材料化接合，**未发现新的确定正常路径阻断**。本审不要求修改冻结源。

本结论是源码与字节接合审阅，不是诊断实际通过、质量改善、独立泛化证据或生产采用。没有运行诊断、原资格、拟合、模型、H、宿主命令或普通 ref 写入。既有 stable 拟合下降不推出逐输出风险不劣，诊断允许把负质量结果完整保存并技术完成。

本次完整阅读三件新执行源：diagnostic_fit_admission.py 246 行、diagnose_saved_critic.py 410 行、minilm_start.py 752 行。材料化只审相对已读父源的完整差分与所有改动接合；原 runtime/Reader/rollout/math/export 保持已读原字，不重新声明整个后端或原科学实现得到新的资格。

## 1. 精确差分与完整源码身份

- minilm_start.py：父 `8b6369e80ac6698449dad6fa0bc7efe8d665ea74` → 最终 `eeb4f3d46793429f440cc12a85e566e2a65ab966`。ENTRY_DELTA `38fec9f71b5329d8e13ed7870b2e51362bc7f6d0` 的 **16 hunks，+102/−49** 已独立正向/反向逐字重构。22 个继承辅助函数全文相同；改动函数仅 authority、原证据 scope、main，新增 fitted_evidence_snapshot。
- diagnose_saved_critic.py：原 `a0d35be688839f931e802b4b1dc721efeae53b2c` → 最终 `cb4180d5ca6b9bbc24cda0e861a82ca51942e00f`。补丁 `bcaa69a7c63d4dbf7793145244f4f8dad99f6a35` **1 hunk，+1/−1**，只把每项核心输出 persist 的 cap 显式设为 2 MiB；双向逐字相同。
- materialize_english384.py：父 `f900165508dff20d61a2816520ae4076d89141bb` → `3b3340d018a791c5dd7604eda974cbc29acea577`。补丁 `14fbe5e1323f2f295948bac0cb70493116998b44` **6 hunks，+35/−15**，双向逐字重构。原持有目录 fd、NOFOLLOW/O_EXCL、fsync、两遍回读及晚 close 门继承不变。
- 运行 source map、freeze、bundle、CONFIG 内嵌 bundle、REQUEST 内嵌源码及 stdin 全接合：**24 文件，629,298 B，11 Python**。每个完整 UTF-8 内容的 bytes/SHA 与 map/freeze 同；没有通过换行规范化代替字节比较。
- 最终父 manifest 的 43 payload/3,252,276 B 与 INDEX 的逐项字段一致。本审不把作者 STATIC_REVIEW 自报结果作为自己的验证结果。27 个直接审阅 Git 对象共 2,849,483 B 完整首末回读相同；嵌入的 24 个运行文件另逐项核 SHA。读取范围在 SOURCE_READS 单列。

## 2. 新 fit 的真实原件准入

admission 先拒绝未填模板，再要求 Root accepted、完整 publication/source publication/job/digest、authority/MF/RESULT pin，以及三份带完整 UTF-8 和全 pin 的 H_STATUS/H_READ/ROOT_REVIEW 对象。

实际机械门核同一 job 的 terminal H0、complete/durable、stdout/stderr 双 EOF、seen/stored/text/hex 长度一致、无 truncate/log error/retry/cancel/timeout。最终 stdout 必须报告 34 完整产物、12/60 原资格、唯一 200-step critic、8 typed heads，且 constructor/forward/task-fit/P-fit/cal/test 均为零。它不接受只凭 RESULT.passed 或数出八个 HEAD。

MF 必须正好列 33 个成员；第 34 个是自身。每个实际文件先后完整 hash、metadata 恒定。RESULT 必须与 SCIENCE_STATE、TRAIN_CRITIC、OPERATOR_CHECKS、EPOCH_OBSERVATIONS、32 个终端前输出条目及原 source freeze/authority 接合。原 268 saved-fit 输入、原证据 before/after 与三个 phase 完成门均保留。

8 组 MASTER/HEAD/EXPORT 不止检查名称：四列各 800 个 F64 权重及 bias，共 **3,204 个字**，逐项按原 exact RNE 重构 Q24；左右 384 权重、32 controls、bias 与实际执行 critic 一致，L1/域限制保持。MASTER 的当前 source-freeze、训练结果、epoch、数据/目标/归一化来源，HEAD 的 cell/identity/query/key/value/local，EXPORT 的完整原字和 provenance 均在门内。量化证书仍只证明有限导出差，不填 teacher/generalization error 为零。

本审另从 Root 已接受普通 ref `07df16632c2399d004f030a4ebc9b99d1bf658e9` 取得 MF 与 RESULT 原字，仅核本接口需要的 schema/pin/count/phase/trace 投影：
- MF：4,151 B，SHA256 `2f61e95138630d84b0dc58be4d958eee5ee56b430cbb949495443e5e26b269af`；
- RESULT：1,590,111 B，SHA256 `db7e62f621575d90df291c19082f0653b3977437f4fe16021384bd6edeea3d84`；
- freeze：3,448 B，`dfa6e998ed966e26091705a9dd35058ca39a4ba9e7c08caf805250573e3c7211`；
- actual authority：3,765 B，`827db4b3d457a73943fe2531bd5e177b434ef3efab6bc835031d5fdc33c1195b`。
这些字段与 consumer 的 200/400/409600000、四列800/四bias、268 输入、32 前缀和完成 phase 相容。这里没有重审全部34个实际文件，也没有通过 JavaScript Number 重新认证原纳秒 metadata；H 与全34实际核收仍是 Root 已完成的前件。

ROOT_REVIEW 在该消费器中是完整保全的 Root 来源声明，机械消费者不重新推断其自然语言结论。request_digest 同样由已批准 AUTH 绑定；不能把这些 trusted Root 字段误写为消费者自行验证了 Git publication/H_START。最终 AUTH 尚须 Root 填入真实对象，模板本身不准入。

## 3. 401 原输入、缓存与曝光边界

独立核对 SAVED_INPUTS 的精确集合：17 原记录加 ENCODE_0256..ENCODE_0639 的 384 packets，**401 件/5,072,520 B**；全部 pin 与原 1,979-member MF 一致。9 项 metadata 保留十进制字符串，源执行时由 Python 精确整数比较，不经 JS Number 往返。

没有 fit packet、FIT_TEACHER、新 encoder 或新 teacher。384 packets 逐项核原 text digest、384 Q24 坐标、384 F64 words、原一次 forward 计数；旧 test learned/P0 的 128 prefix packet 同 baseline 所见字逐一比较，共 **49,152 对 F64 字**。两组完整 cache 是原实际 cal/test 保存字，不能叫新模型输出。

原 owner 行顺序固定为两组各 32 行。旧 learned/P0 全根上界、四项 tie→Abstain 的负结果被明确保留，不用新结果反写旧记录。原 CAL_TASK_SCORES 只作实际选中 readout 的相等检查；没有虚构不存在的旧 TEST 全 score 表。

两个新输出表各 96 trajectories 必须成功 persist/readback，全部 192 完成和 64 baseline 对照成立后，才写 NEW_OUTPUT_COMMIT；之后才打开 outcome 文件、解析标签和旧 comparison。旧 RESULT 在此前确实被整文件 hash，但不解析；历史 CAL/TEST 已曝光被显式承认。因此这是曝光后固定诊断的标签解析顺序，不能宣传此前物理未见或新 IID 评价。

## 4. 原动作、baseline、P 和共同目标

诊断调用冻结原 rollout/compare，不另造模型或 policy：
- baseline 是原廉价固定 LR 路径，真实 nominal 4 encoder、2 paid task head，critic/control/P 费用为零。新缓存表示只删除顶层 mode 和规范化 encode.physical 标志后，与原 baseline 的其余全部语义字段逐字相等。没有换成额外付费 baseline。
- learned/P0 使用原完整384+32 controls、合法动作、Q24/Q32 缩放及 clip；唯一合法最高分才选该动作，多重 tie 仍选 Abstain。selector_table 输出实际 selected gap=(maxlegal score−selected score)/Q32，允许正 gap，不假称 tie-abstain 总是 argmax。
- 每次 Refine 仍实际计算冻结 P step，并按原预算记账。P0 是旧 f=0 中实际 reset-to-zero 干预，仍收其计算费；它不是非零递归同 true-P 的表示消融。
- Emit 按 side0→side1 次序，每侧先 reserve/settle 和设置 paid_mask，再执行 head；第一侧失败不会补造第二侧执行。partial trace 保留已费、held、paid 和未返回事件。
- 两个 split 分别使用同一原 uniform32 law、固定原 f=0 J；逐行与同 world baseline 比较，单列左右错误、联合四格、完整 nominal 费用和 exact rational mean。没有把两个独立 worst 值相减、没有偷换 μ，也没有推广到一般递归 NDU。

原 J 的效用尺度与费用不变；缓存不让 nominal encoder/paid head 免费。反过来，真实缓存读取、整数运算、P/critic/task head、输入审计和序列化是本次额外物理工作，不能因 0 forward 就写物理价为零。费用/energy/generalization 栏仍未知。

## 5. 独立静态计量

64 baseline +128 conditioned rows =192 trajectories。每个 conditioned row 至少一次、至多三次 critic；至多两次 P step：
- critic decisions 128..384；
- task head returns 128..384；
- 总 head attempts/returns =8×critic+paid，范围 1,152..3,456；
- projection multiply terms 上限 1,536×3,456=5,308,416；
- control terms 上限 128×384=49,152，control returns≤1,536；
- P steps≤256，terms≤16,384；
- cache serves 512..768。
这些是源码循环与成功轨迹的逻辑计数，不是已经测得的运行/物理 FLOP。失败保留原 work prefix，不回填完整计数。

九个 core 输出每项2 MiB；EPOCH_BEFORE 2 MiB、SCIENCE_STATE 16 MiB、EPOCH_OBSERVATIONS 4 MiB、RESULT 16 MiB、MF 2 MiB，正常14件合计上限 **60,817,408 B**。1 GiB 主 read、2 GiB epoch read、256 MiB 写及 calls/open cap 保持；771,751,936 B 是文档所述完整块 normal 请求上界，短读逐次预留并可能提早失败，不是无限重试保证。

600/540/580 秒与3 GiB是拟派 H/工作/收尾及 MemoryMax 合同，不是观察耗时/RSS；1秒 free 节流没有硬最大观测间隔。epoch 库 import 保留但不构造 InferenceSession、Tokenizer 或 encoder，不称 imports 内部全部 I/O 被应用计量器覆盖。

## 6. 失败、late prefix 与材料化

核心按真实到达顺序附加 episode；异常停止后只尾核已读输入，不补造未访轨迹/输出。主入口独立捕捉核心、epoch、源/authority/旧新证据、CPU/free 和输出失败。RESULT 之前保存真实输出 prefix；已写 RESULT 之后发生 MF、close、deadline、最终 free 或 stdout 失败时，最终 H/stdout 必须失败。协议明确三者联合接受，不能只读取早写的 RESULT.passed。

材料化新目录与原 source/fit/negative 文件分离；只写24源码+approved AUTH+receipt。CONFIG/bundle/每件 full pin/freeze/JSON/五个 Root 槽全部通过后，11 个 compile-only 调用才运行；它们全部完成后才能首次创建文件。不会 exec/import 编译对象，也不训练或运行诊断。源码629,298 B，加最大AUTH/receipt各65,536 B，写上界760,370 B<1 MiB；两轮25件回读及 late close 继承。CONFIG模板777,880 B仍在1 MiB stdin cap内，Root填真实AUTH后必须重算整份配置pin并再次检查cap。

最终诊断 actual、质量、生产采用均保持未发生。Root 可据限定源码结论继续自己的批准、材料化和单次执行；执行本身及是否带来质量/风险改善不在本审结论内。
