# 最多两次共享 W、J-only 更新：独立源码同行审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对本报告列出的冻结源码、数学定义、同点反向接口、有限候选顺序、保全和安装入口，未发现必须修复的确定阻断。根可继续既有实际输入／资源审查；本结论不表示新训练、安装或独立读回已经通过。

对象为 `ndu_shared_w_iterative_J_v1/source_package`，MF 188011 B / `b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553`；ZIP 5042257 B / `e6d28cd5e546098cf07671cf1517b520170ef50584c828d6ab426c6d35e315b4`。原包未改。

本审2484项字节、JSON关系、字面计数和AST元数据检查全部通过。782载荷加MF共783个ZIP成员逐字、CRC和EOF核同；342份Python仅AST/compile，零warnings；733个父包成员逐字继承，49新增载荷对应完整安装packet。全源含MF11977468 B，小于既定32MiB来源上限。

未运行候选、Torch、GC/native、codec/target、梯度、proposal、端点、独立科学reader或数学资格。`actual=null`。完整结果、审阅器和带SHA读取清单随报告保存。

## 1. 精确读取范围与起点

完整阅读16个活跃／控制模块：`iw_contract/experiment/endpoint/projection/proposal/inputs/origin/budget/store/sources/codec/readback_pages`、`tl_report_shape`、`run_once`、`BUILD_METADATA`、`INSTALL_SOURCE`；并核五份正文、三个模板、有限计数和安装packet。

继承语义复核集中在 `sw_sources/environment/cached/replay_source/trial`、`eg_sources`、`word_direction`、`gc_objective/reverse/capture`、`gh_capture/retention/targets/io`、`ep_replay`、`fresh_tensor_words`、`modal_native_adapter`、`native_c0_client` 的真实调用链。其他继承件做完整身份核验，不将733件同字说成733件全部重新全文数学审阅。逐件层级见 `READ_SCOPE.json`。

父MF为 `d7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e`。明确区分V5 F来源 `08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a` 与V6 replay／环境转移来源 `3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553`。本包不重新执行旧F/R、不伪造其normal。

起点为原NDU-only TRIAL已接受的本地W：1572864 B / `4418e8d455b108077c6b60a1da05ab8fe8573012f4e45176ab1df0b4e4fb3433`。已核producer `1a2be255b14-49c7-bfe9`、独立reader `1a2bea0e895-49c7-d3af` 的原request/START/STATUS/LOGS、完整流字节、收据、RESULT、PROJECT RESULT、两票据及五个保存F64词。

解析只用于核字段，内层u64原封套字节不重序列化。reader stdout真实placement与结果两行分别处理；pretty receipt与stdout比较语义而非强求排版原字相同。原大型归档本轮未重读；新运行仍须依原八个root-review字段绑定根已有的完整来源审查。这里没有新增或删减准入门。

## 2. owner 与第二轮同点关系

`iw_experiment.run` 以真实接受W、五词和两PROJECT票据初始化。每轮重新八Linear/pool，先与上一接受票据的raw/unit词及F64 embedding字节比较，再运行完整新N2。五scalar词必须在反向前匹配上一接受值；第二轮额外核上一新trial的18项output identity／payload pins。

新梯度来自当前owner的新图，不复用旧R cotangent、反序列化Torch图或仅更换W标签。第一轮尚无本包trial输出清单，使用原实际票据和五词；第二轮才用本包上一trial完整输出门。各current/trial有独立Store、run identity、scope、iteration、endpoint和W pin。

第二轮只在第一轮接受后发生；首次拒绝或无候选即停止。当前scope全关闭后才执行trial；trial的真实图、native QUIT、计数和typed全读回关闭后才选择owner。HOLD保留当前W，不改checkpoint。若第一轮接受后第二轮失败，已耐久SELECTION仅为局部事实，整个normal仍失败，不自动外部采用。

## 3. 共享 W VJP 与条件导数

唯一可训练对象是768×512 F32 `language_model.embedding_projection.weight`。八输出共享一个实际Torch Parameter，H/mask固定且不要求梯度，Linear无bias，pool/norm/unit沿旧公式；norm须严格大于1e-12。原raw/unit F32词精确提升到GC F64 embedding。

current原五列GC reverse只消费一次。新Capture保留两份 `gc.J.root.{row}.complete_return` 值与ACK；`backward`核row identity、input tape identity、center_reverse phase、原六字段ACK和reverse实际embedding，再生成八seed。input与initial两条embedding通路在原GC累加，上下文权重已在bar内；Torch单次八输出VJP不再除二、不再加旧R。

F64 seed转F32的实际词保全；VJP的F32返回和F64精确提升均保全；W词必须未变，消费后Live永久失效。新F32累加次序可能不同于旧两个R求和，文稿明确新数值profile，不声称逐字等同。

该反向是当次18叶五列hard表保持固定的条件伴随。它包含actor/event、物理状态、readout、input/initial和既定状态依赖ψ链；不含hard codec/reward随W变化项，不能称完整硬梯度、IEEE程序导数或全模型训练。

对 `(1+rho)y+kappa*y^3=mu-A*tanh(z)^2`，正导数域内分母 `D=1+rho+3*kappa*y^2`；除mean/z项外，分子保留 `-y*d(rho)-y^3*d(kappa)-tanh(z)^2*dA`。原adapter把这些项经固定sigmoid/affine及边界特征转为full_state；原reverse只加一次，系数诊断bar不再次累计。固定映射参数不等于每个节点系数值固定。原64步有限词三次逆未被冒称可微实数根。

## 4. 唯一proposal与有限单调结论

唯一候选为原dyadic20 J-only proxy、固定1/16和实际F32落点。零proxy、无F32变化、原J-bar词对真实F32位移的精确点积非正均HOLD停止；无Gram/QP、H方向门、回溯、第二步长或另选方向。

每次393216项用原F64/F32位解释和分母 `2^(1074+149)`，96个4096项block保存局部／累计分子；最多两次786432乘积／192块。本审静核公式和字面计数，未运行整数乘积；正词点积只是proposal过滤。

候选重新八Linear/pool及完整N2、codec/reward/C0。`decide`按保存F64词的精确Fraction，只接受新J严格增加；四H全部差异仅报告、不设floor。零词增量即使显示舍入也不接纳。

正文有限归纳成立：实际起点绑定、当前再现五词、trial及保存关闭成功、选择只用严格词J比较，则所选已验收J非下降、每次实际更新严格上升、最多2次。它不保证找到候选、两次都接受、实数NDU／四H改善、自然泛化、偏好校准或参数全局最优。“global J”仅指固定两开发行的完整递归目标。

## 5. 目标、费用与释放顺序

J仍是raw-log action/context CE，四H仍是normalized gross event/action/context CE，eta固定4。未去除raw log-mass或把四H改称J。ψ映射参数与范围、由四个真实Fraction构成的既定joint utility都未训练或改变。

PRICE=1/2000及费用位置原样：Stop static15；paid terminal在C0前；current在inverse外；dynamic root在action payoff；critic在行action CE后。每行fees与baseline按值身份核同。规范tariff不是CPU、墙时或I/O实测成本。

每endpoint两行18 bundles／72 payload。Targets构造只处理来源描述；完整emit/seal与typed分页读回后才读三份已曝光export正文，随后真实hard reward进入GC。`before`是每个独立scope的首次释放标签，不是复用旧baseline生成。

`iw_codec`相对gh_codec唯一变化为完整pre-target返回的分页publisher；序列化、评分、可见性及顺序不变。publisher相对0610仅最终逻辑label变，shape核原字。每64 reports成页、完整compare、最后ACK绑定全部页；本次跨报告alias门真实核，不用旧样本替代。

## 6. 有限计数、保全和截止

current每个18 native commands／8 contexts／8 VJP／71 callbacks；trial每个10／8／0／39。最大4 N2、32 Linear、32 pool、2共享W VJP、2五列reverse、1024 ticks、72 bundles／288 payload、56 commands／220 callbacks；0新foundation、FD、历史资格重跑。

公共8 decode只在origin一次。各endpoint从旧字面计数减8，四端点最大584 decode／576 visible。reviewer以AST字面值独立核三套计数，未调用计数函数。正常条件停止按实际current/trial数量核矩阵；失败不补期望调用。

work18000、close1800、绝对端点 `min(entry+19800,close_start+1800)`、normal20100。work alarm先标expired并武装hard出口再抛异常；关闭不继续科学，receipt/stdout同一截止，最终不撤timer。各Store沿同一绝对close端点。

父CPU18000/19800、AS16GiB、单CPU／线程1；最多4个原native session各CPU20/25、AS128MiB。hard出口终止已登记native后 `_exit124`。强杀或存储失败只保证已有耐久前缀，不承诺完整receipt／ZIP。

合计最多5 Store、evidence24GiB、raw23GiB、200000文件、32768captures；metadata256MiB、ZIP_STORED25GiB、启动空盘64GiB。失败尝试消耗reservation，单scope原较小blob/typed门不放宽。一时仅一个endpoint的Torch图存活。

这些是拒绝界，不是已测RSS或完成时间。文稿H≤16MiB／hidden≤24MiB只是数组小计。每endpoint pre-target与close各一次全读回，加origin最多9次；没有接入另一缓存profile，不能据其小样本性能保证本次完成。

## 7. 入口及安装

run_once先建Budget，再读来源／输入。完整source准入后才运行；源后核覆盖新自身（含父全部字节）和V6库存，V5由其source_after完整门核验。PROCESS、全ZIP每成员CRC/EOF/SHA、ARCHIVE_REPORT、receipt/stdout均在同一close；primary或preservation错误阻止成功。

安装normal使用真实stdin，735510 B packet小于1MiB，timeout420／256MiB，packet SHA与脚本全文均核同冻结源。只复制父733件、解码49新增件，create-only、逐文件fsync、新目录／直接parent同步、前后metadata、完整MF与342AST；不import候选。其内部work300+close60／绝对360、CPU240/300不变。

BUILD_METADATA保留八root flags初始false，最终需根真实review／actual-record descriptors；不自动发H，不把本地接受W说成外部已采用。本审不另设或放宽这八项。

## 8. 尚未完成的实际范围

新包安装、实际资源／环境复核、current再现、proposal/trial、收益和独立全归档准入未由本审执行。新saved-reader是一份具体计划；旧三臂reader不能因label相近冒充本包reader。生产成功后仍按原计划核同点图、ACK、owner选择和全档，不能只读RESULT passed。

这不是新增阻断：原包已明确分开生产者内部关闭、根normal／全档与后继独立reader。无需为本peer改冻结包、重跑旧资格、扩数据或改接受标准。

完整读取层级／输入SHA见READ_SCOPE.json；2484项检查见METADATA_CHECKS.json；纯标准库审阅器为check_metadata.py。未来实际结果保持null。
