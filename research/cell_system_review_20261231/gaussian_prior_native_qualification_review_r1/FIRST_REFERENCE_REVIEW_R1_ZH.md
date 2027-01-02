# 首次 Gaussian one-edit reference-only：完整依赖与配方静审 R1

## 结论

冻结 R1 的 51 个配方与预期状态之间，未发现需要先修改的静态不一致。预期分组：13 成功、24 结构拒绝、7 绑定拒绝、7 数值拒绝。38 拒绝中的5项是精确长度/work前置检查，因此计划51次案例评估、46次 word-operator 入口。实际返回仍须由首次参考运行保管后验收；本报告不是参考或native执行通过。

本次仅全文源审和独立 V8 字节/整数检查。没有导入候选，没有调用 make_cases、migrate_words、RNE、官方 assembler/verifier/compiler、HIA、native、模型、训练或owner；没有派发工作流或修改ref。R0/R1冻结源全部保持。原R0的76计数错误保留，R1计划明确51+13+12+2=78；预计28 success、38 Core refusal、12 ABI refusal。

固定控制manifest：75c23fadeb971b12874a65587109ffbd73c3a89c，6486 B，SHA256 2f7f3dbd188e46b463243aaabbe0408c3d0c984cacf2e3ef75b1d8c872703957。
48件原交付胶囊：3dd9821c4fc6aa8b3aecac6d3498a088c43460af，586385 B，SHA256 147e28a68006450f098e6568d69262cadf313e1bf46b1f17049aebb81ac8b4c1。

## 一、准确发布目录

运行prefix：research/cell_system_review_20261231/gaussian_prior_native_qualification_r1/。

该目录必须严格为manifest的43文件加CONTROL_MANIFEST_R1.json，共44件。43件508810 B，加manifest为515296 B。不能放README、完整交付胶囊、diff、额外结果、workflow副本或__pycache__；ci_common.verify_capsule/check_namespace也校验完整目录集合。

唯一活动workflow：.github/workflows/hepta-gaussian-prior-reference-r1.yml，Git8dfd7762e57a68ad0e30e30efb1f3ef346095e81，6813 B，SHA256 0a66599ae6e561ee7ad90c2295abd9006c55c0668a27853a1fefecf582ee152b。

执行必需发布清单因此是45件、522109 B，完整路径/mode100644/Git/bytes/SHA在FIRST_REFERENCE_PUBLICATION_PATHS_R1.json。该清单Git25167041e86a49eb6c363362b048f95aae2cf763，23121 B，SHA256 a76d4caf121926cb5d70ce5d73f583cee05d41945446936c7a7227c6b061f1ca。已全文Git读回一致。

外侧审阅prefix：research/cell_system_review_20261231/gaussian_prior_native_qualification_review_r1/。原CONTROL_SOURCE_CHECKS_FINAL_R1.json、ACT_R3_TO_HELD_SERVICE_R1.patch、workflow_native.yml草稿和CONTROL_CAPSULE_R1.json以及本次4件审阅文件都放这里。若全部同时发表，共53路径；运行目录仍只有44件。清单自身由外部Git对象绑定，不包含自身SHA的循环。

不在.github/workflows注册native草稿。该草稿即使位于外侧audit目录也只是文本。Root用fresh parent作非force CAS，列出的执行路径须缺失或已逐字相同；其他main内容不动。首次提交token仅[PRIOR-REFERENCE-R1-ONCE]。本报告没有执行该操作。

## 二、43输入的Git取得路线

Root已在同一公共仓创建并完整读回43源/manifest/workflow的Git blobs。发布时直接以这些blob构树；运行时第一个actions/checkout取触发commit的${{ github.sha }}，fetch-depth1、persist-credentials=false、非cone sparse，只取运行prefix和该workflow。随后prepare先核manifest SHA，再核43件全bytes/SHA和严格namespace，然后复制到新运行私有frozen目录并再次完整读回。

工作流不解包48件大胶囊来充当运行目录，也不从某个旧临时盘取源。全部43路径及Git对象在上述机器清单execution_publication.rows中，role=manifest_input的恰好43项。26个Python源均作AST解析；其中未来compile/native/saved-reader源虽被固定，并不在reference分支执行其阶段入口。check_control_source.py也被固定/解析，不借先前source-only结果充当本次参考。

四个既有公共fixture完整base64已嵌在prototype/FIXTURE_SOURCE_R0.json（33d17feadcbfdf93a11709294c05bc6ae0fa18c4，76227 B，11d2e015ef222b41b70891d51de6937f37fcf50c7104010fec83d7feed9947a8）。源revision431cbc500503849e9381e8a0124ac50b011de7fa，路径codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/{model.bin,native_seed.bin,native_t1.bin,native_t64.bin}。首次运行不需要额外请求旧host、旧artifact或旧模型服务。

四原件分别为model1712B/SHA49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525，seed17584B/SHA606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5，t1 17584B/SHAdbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea，t64 17584B/SHA3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273。本次独立解码全SHA再次相同。

## 三、完整外部依赖

第二个checkout为TrillionniumFoundation/Hepta，固定dc7c2d68440cc030426054e19665b6f20a85290a。sparse paths为/hepta/、/docs/HIA_BYTE_WRAPPER_ABI.json、/docs/HIA_CORE_EMITTER_ABI.json、/docs/HIA_CORE_LOWERING_ABI.json、/docs/HIA_MACHINE_OBJECT_ABI.json和/pyproject.toml。

实际只复制固定inventory的250件、3820564 B：245 Python、4 ABI资源、pyproject。逐件同时核Git blob、长度、SHA，最大件hepta/hia_agent_service.py为212587 B。运行副本namespace严格为250件加SOURCE_COMPLETE_READBACK.json；不使用官方checkout其它文件。inventory本身包含在43输入中：99e1b7fd256173226d0734eb005ab8bd6870ef85，57248 B，SHA295a3c5e2dbe67aa84bbbe761a79c8460c71a049707a12a38abb22b4a095922f。

| 依赖 | 固定或实际绑定 | 本次用途 |
|---|---|---|
| actions/checkout | 11d5960a326750d5838078e36cf38b85af677262 | 两次指定Git来源 |
| actions/setup-python | ece7cb06caefa5fff74198d8649806c4678c61a1 | Python3.12.16 x64，check-latest=false |
| actions/upload-artifact | ea165f8d65b6e75b540449e92b4886f43607fa02 | overwrite=false、14天、原件保管 |
| Runner | ubuntu-24.04/Linux/X64，新push/attempt1 | 新身份，不复用旧allocation |
| Python | 实际版本须精确3.12.16；-I -S -B；完整解释器SHA | 参考及独立Fraction→binary64路径 |
| git/sudo/systemd-run/systemctl/env/timeout | 准备时固定实际绝对路径及全SHA | 原服务与有限控制 |
| ld | 环境探测记录绝对路径及SHA | 只绑定，本轮不链接 |
| systemd/kernel | PID1=systemd，cgroupv2 cpu/memory/pids，pidfd，sudo非交互 | 真实限制与原服务终态 |
| stdlib/加载模块/映射库 | 完整受限清单及逐文件SHA，前后重核 | 冻结实际运行环境 |

没有pip、Cargo、Rust、Bazel、GPU或模型服务依赖。网络供应限于两个Git checkout、固定Python action及artifact上传；数值服务使用本地冻结源。/usr/bin/true是sudo准入探针，未列为六个散列工具之一；Bash及Actions执行器也是基础设施，不能声称所有基础设施二进制均由manifest pin。

环境阶段导入固定Hepta模块并检查helper选择状态，但禁止列明的assemble/verify/emit/compile/native入口。reference也重新导入同闭包作环境审计。因此“compiler0”不等于没有执行Python import或环境辅助函数。stdlib≤4096文件/192MiB，排除site-packages、test、tests、ensurepip；这项源库存不是RSS声明。真实AS和cgroup限额分别核。

## 四、资源与先保管后验收

准备CPU20/25s、wall90s。环境-only探针CPU10/12s、AS512MiB、wall20s，外timeout27s+3s。参考服务CPU120/125s、AS512MiB、alarm180s、外timeout190s+5s；systemd实际MemoryMax2GiB、CPU100%、Swap0、Tasks64、KillMode=control-group、RemainAfterExit=yes、Stop5s。参考控制CPU45/50s、wall290s，收集CPU30/35s、AS512MiB、wall60s。服务前真实free>=1GiB；raw64MiB、stageZIP66MiB、总artifact192MiB，Actions job20min。未修改原预算。

首次顺序是：实际身份/环境/源绑定；完整51输入与GENERATED_INPUT_MANIFEST先保存；每个CASE_INTENT fsync后计算；真实return和全部output先保存，再检查冻结预期；13成功逐个比较全部2178质量字和精确raw-lift误差；最后源/编译器/环境前后核、RESULT、ZIP/CLOSED、原服务exit0/pidfd终态/原cgroup空及closed、controller closure和artifact上传。

成功必须联合真实外层与无FAILURE、原件完整。已有RESULT不能覆盖late failure、监督或保管失败。环境/依赖不足或状态不符都停下，保留原identity，不自动重试。REFERENCE_ACCEPTANCE_TEMPLATE_R1.json仍accepted=false，archive/result/binding=null；本次没有新native执行许可。后继必须独立读完原reference artifact，再冻接受记录及另一个新运行身份。

## 五、公共边界

公共Git仅含通用源码/协议、四个原公共fixture、静态预期与审阅。当前交付全文扫描无真实账号/账户路径、运维job、原PID、内存地址或私有研究内容。通用$RUNNER_TEMP、/proc、cgroup路径及将来字段名不是实际原回执。

将来Actions原artifact包含真实运行身份/环境/process事实；.private后缀不是平台ACL。公共仓Actions artifact应按实际访问规则处理，不能称私有。收回的完整控制原件进入私有Library/私有研究保管，不复制到公开Git；公开结果只给去标识投影、内容SHA、计数、失败和范围。本静审没有新artifact可声称已保管。

## 六、51配方的独立核对

已全文读planned_cases、reference_words、abi、四emitter/对应Core、原gp_model_valid、materialize_reference、oracle_lift、call_layout和78-call inventory。CASE_RECIPE_STATIC_AUDIT_R1.json逐项列出51个ordinal/id、修改、最早守卫和预期码，还列完整78-call映射；不按标签直接假定测试通过。

另作独立V8原字节检查：四base64全SHA、六模型数组域、原帧头/2178质量字；仅用指数整数加减及SHA检查六种派生模型，无完整request构造、浮点/RNE或候选调用。首次审阅base64小工具不接受原折行，解码前拒绝；只在审阅工具去CR/LF后继续，原源不改。该小工具失败保留在FIXTURE_WORD_STATIC_INSPECTION_R1.json，不是候选/科学失败。

原帧(cursor,history,generation,sequence)为(0,0,7,0)、(1,0,7,1)、(64,0,7,64)，全部tag与model一致，tag首word=0x29f63969a7bece6a；S144都ONE。seed c=ONE/q=HALF；t1 c=0x3fdfffffffffffff/q=HALF；t64 c=0x3fef03ab71da00f1/q=0x3f9f8a91c4bfe22c。各最小质量指数相对floor的余量46、50、880位，足够单次保守factor32。

原wp/wh min=0x3f6b0f21c8e28f1c、max=0x3fa8013579a7a383；最激进÷8后min0x3f3b0f21c8e28f1c、×8后max0x3fd8013579a7a383，仍在[2^-20,1]。全部产品/缩放都正常且远离上下溢。正常域内二进制幂缩放与RNE交换，故identity ratio1、tilt ratio{1/2,2}、quarter1/4、four4；两个负控为1/8、8，预期应在ratio守卫而非模型域拒绝。这是源码/正常域符号推导，未运行产品或树。

13 positives=三个原frame各4mode+一项明确synthetic sign permutation。独立字节检查已确认六种派生模型节点/动力学和wh不变、三个opaque identity均非零、新tag与old不同。gen7→8。identity仍经过归一化，不承诺质量逐bit不变；13 repeats是同一输入重复，不是迁移结果再输入的组合幂等。

old_prior==frame144使用原fixture及与原native seed相同产品/pairwise route的既有语义。本次核保存ONE与相同helper/顺序，不声称重新运行树得到ONE。首次reference将实际重算，不符就保留失败。t1/t64 lastbit0；合成case12交换两1089质量半区并history改1，只有内容结构作用，不获得真实native历史/owner许可。

正质量、ratio范围和原sum容差给weighted total<8；one-edit最小质量保守损失32远小于原fixture余量。normalization≤1，pairwise+division误差远低于原±2^-40容差；likelihood在[2^-11,1−2^-11]，metadata c/q与边界的距离远大于舍入误差。具体完整输出和raw-lift误差<2^-48仍留给首次参考原件确认。

拒绝分组：前18项头/模型/frame/identity结构拒绝，再加wrong_seed_metadata及5个长度/work，合计24；7绑定为frame tag、同/旧generation、错误S、两种动力学改动、旧tag重用；7数值为zero/NaN/negative mass、sum outside、ratio1/8、ratio8、post-floor。model prior zero/NaN由模型结构守卫先拒，不能误计为质量数值拒绝。

两种动力学负控同步交换节点及其互补，逐节点域/互补仍成立；实际前两p/h字均不同，故全字节动力学比较必异。原validator不要求排序，也不把opaque tag当模型内容认证。old_frame_tag改首word0确实不同于非零原word；wrong_prior_sum=ONE+1仍在宽数值域，因原S绑定不同拒绝。

weak t64负控：floor=2^-960；首mass=floor，另2177项u=RN(1/2177)。旧总和与1只差RNE及极小floor，12层pairwise误差远小于2^-40。仅wp0÷4，影响两符号各33项，共66项；其中首tau=floor/4，另65项u/4，还有2112项u未缩放。u>2^-12，2112u>2112/4096>1/2，舍入不跨1/2，因此新M>1/2、首normalized<=floor/2<floor，在post-floor拒绝。最小中间tau*likelihood>=2^-973仍正常，不是隐含下溢。这是人工codec输入，不声称真实native t64可达。

## 七、两个邻接布局与ABI

两邻接都用standard index5=native_t1/tilt。allocation0=32B前红区+38720B连续source/output+32B后红区=38784B；allocation1=32B红区+1B dummy+32B红区=65B，总38849B<65536 cap。

| 方向 | source半开区间 | output半开区间 | workspace |
|---|---|---|---|
| source→output | allocation0[32,21104)，len21072 | allocation0[21104,38752)，len17648 | allocation1@32，len0 |
| output→source | allocation0[17680,38752)，len21072 | allocation0[32,17680)，len17648 | allocation1@32，len0 |

两段相接不重叠，cap21073按每个loan，不按完整allocation。中间没有红区；检验全部backing，只允许完整output区间变为expected。source、外围红区、dummy不变。不能误称3个独立分配或中间也有红区。

ABI12项=三范围各extent21074/null0+len1/ptr2^64−8+len16，另三alias pairs(0,1)/(0,2)/(1,2)。alias将workspace显式改len1，确保是真重叠。高32位码分别extent1/null2/overflow3/alias4，正常Core状态在低32位。所有拒绝预期全backing不写。最后5个standard长度控制均在wrapper cap内，故到Core精确长度守卫；不与ABI extent控制混淆。

## 限定最终意见

可继续原45执行输入的首次reference-only准备；未发现要改冻结R1的配方状态或邻接布局。完整51表和字事实是静审附件，不是PASS数据。实际78 native仍0；one-edit没有owner采用、无限次edit、fresh native历史逐bit重放或新统计样本资格。
