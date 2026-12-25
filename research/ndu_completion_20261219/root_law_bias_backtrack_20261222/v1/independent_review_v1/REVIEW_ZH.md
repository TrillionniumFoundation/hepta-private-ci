# 有限回溯 runner／IO／预算／收尾独立静态审阅

## 结论与身份

在下列固定版本的限定范围，未发现必须修正的确定实现错误。没有修改源、导入候选、解码数组、运行资格／模型／新算法、调用云资源或写 Git。
被审冻结根：/home/qian-qi/.cache/ndu-root-law-bias-backtrack-source-282018167c22-v1/runtime_v1/frozen_v1。
SOURCE_FREEZE：13875 B，SHA256 22805aee351a55305e2a3062e217d559407fc3729facfd81a16ee21a9c3fd225。
作者 SOURCE_MANIFEST：9484 B，SHA256 8bb67684bf9094b39a5dc5d481a00e59b80262068e89507d557bc0a3b5fcf59e。
本轮全文读取36个冻结文件，其中32个Python文件、4024行；另读交付／费用／发布分组及原freeze元数据。不是74件全部科学含义重审。
36件读取SHA与清单相等；末次file_info的size/SHA/version全部与首次读取相等，均single-link。完整逐件身份见SOURCE_BINDINGS.json。
相对原55件的清单比较：49个非freeze成员不变、5个改动、19个新增、0删除；freeze另变。该比较是身份元数据覆盖，不冒充49件原件本轮全部重读。

## 实际调用链

source/backtrack_prototype.execute固定k主序、seed次序；仅消费已冻结候选表与原STEP600／512训练输入。
source/backtrack_runtime.run_trial使用原BiasEdit、weight_witness、endpoint_pass与endpoint_row。没有调用fit_reference或执行新reverse；导入历史prototype仅复用phase、identity、teachers、retain_partial。
execution/contract将science入口切到backtrack_prototype；run_once保持先全源／实际publication／runtime／原输入门、后显式science路径导入。
gate.check_modules已列新六模块；被要求出现的reference_graph等仍由保留的prototype导入链提供。没有从此推断全Torch包依赖证明，runtime_extra源码明确只有其列定范围。
父saved_outputs分派至backtrack_saved、backtrack_saved_control、backtrack_saved_rows，旧固定三候选checker不误用于可变次数库存。

## 每次试验预留与费用

Work.reserve拒绝第二活动项、重复(seed,k)、第25项与非法k；返回含两阶段完整上限的reservation。
prototype在run_trial前，通过原Output.json完成RESERVATION.json的写入、flush、fsync、close，再记录控制事件并检查deadline／剩余空间。预留持久化失败不会开始模型调用。
此预留是逻辑工作量记账，不是为整个试验预占磁盘字节或保证剩余时间足够；文稿与源码均不承诺24次能完成。
每次10条见证＋1024端点；Dense=82+393216=393298，forward MAC=111872+661946368=662058240，q+节点=34+144384=144418。
24次逻辑上限为24816attempts、9439152Dense、15889397760forward MAC、3466032节点、12288对行、384卷及49656次角色复制。
ObservedOutput在证据写入之前折叠实际记录，保留attempted／operation-returned／validated区别。Work.finish核每阶段完整实际数及proof；父SavedWork从原trace重折叠相同费用。
新reverse API为0，上游4608次单列；reverse MAC仍null。MAC不是全部CPU、IO、解析或壁钟成本，也不是已选live路径的部署成本。

## 1 GiB与最多24次的关系

WORK_PLAN与BACKTRACK协议明确：24为有限搜索逻辑上限，不是原1 GiB／1200秒内的完成保证。
Output/Sink按实际写入压缩字节限制总量为1 GiB减8 MiB；保留原128 MiB单件、16 MiB单行、128 MiB未压缩流、64 MiB数组载荷门。
8 MiB仅留给最终控制产物，不证明所有末次写入必成功；外层仍对含最终RESULT／MANIFEST的实际库存总字节作1 GiB门。
达到IO／空间／时限门即停止当前run，不裁去旧卷或负样本，不降低记录量，不自动新key补跑。原keep-free与初始空闲检查保留。
因此资源不足的结果只能依完整外层合同判为未完成；不能将未跑完八槽说成all_rejected。继续研究若需新预算／版本须另行预声明，当前源未做此更改。

## 原角色、数组与异常收尾

每试验从原model_identity建立独立BiasEdit；只允许theta.image_refiner__2__bias改变，其他参数／buffer逐字保持。
每条见证及端点finally均复制baseline并验证；run_trial再以inference_mode恢复、核全模型身份、requires_grad／grad和linear绑定。
完整试验恰2069次复制：20次见证角色／恢复、2048次端点角色／恢复、末次baseline一次。父checker独立核完整事件顺序、候选NPZ字值及非bias身份。
最终三个模型和public／ids／targets／labels数组首末身份均核；未恢复或额外补救复制不会成为完整通过结果。
TrialOutput仅将单文件名映射到seed/k目录；TRACE记录键映回原endpoint_pass期望的seed/TRACE形式，WITNESSES键保持原形。未见该接线产生重复名或库存冲突。
异常保留首错、cleanup_errors和partial；已有IO错误时不会尝试重写同名失败数据。配额失败可能留下不完整压缩件，不能据此宣称全部partial数组已成功落盘。

## 未决状态与真实终态

Search只在完整四门、角色恢复与证据关闭后提交当前结果；首个非空结构化失败永久锁存。
失败时活动槽failed_incomplete、未启动槽not_run_due_failure，已有选择降为provisional；next拒绝failed状态。fail(None)不能重开搜索。
all_rejected仅由无failure、无active且遍历完24个逻辑槽的完整搜索产生；资格拒绝无需物理调用，实际拒绝须完整端点。
run_trial的TRIAL_RESULT写失败会使返回complete为false；prototype事件／SEARCH_RESULT写失败亦进入失败状态，不能继续下一候选。
原Owner a242cbb4...保留：一个Popen新session、真实wait、先确认未reap的组再清理、adopted drain要求ECHILD。日志失败锁存且不跳过清理。
真实SIGKILL无法承诺进程内finally全部运行；由child实际非零／缺失文件／父核验拒绝判未完成，不能猜测已恢复。

## 完整库存与父端消费

完成n次试验时，每次9个控制／候选文件＋16个ARRAYS＋16个TRACE=41件；内层8+41n，外层再6件，即14+41n。
完整流数1+17n、记录数1+524n。父checker核全量集合、每件128 MiB、总字节、内外manifest、压缩写入账、每条负项与未决CE行。
父端重算保存Fraction均值、root矩均值、root CE区间差及四门，逐seed而非pooled；Armijo使用精确整数／Fraction门，不将参考导数当q+梯度。
父端不重新计算exp/log，也不从全部ARRAYS独立重建完整q+律；数组卷作库存／SHA封存，候选64bias另按NPY布局逐字核。不得将本review写成独立端点数值重算。
内层SEARCH_RESULT或RESULT.passed不是整个任务唯一资格：它们先于最终driver／parent／最终库存门写出。后续失败仍须拒绝；实际outer/H退出0、child0、ECHILD、首末身份和全部保存核验共同成立才可交付有效结论。
collector的最终总字节／deadline检查也晚于RESULT保存；仅取其RESULT.passed会遗漏该尾门。当前正式合同要求真实outer终态，因此此处未构成错误通过路径。

## 已有资格与本轮边界

作者44例资格源码明确使用合成决定、标准库候选字值和状态边界；本轮只读其源码与计划，没有重跑或独立复核原H终态。
它不覆盖真实TrialOutput压缩IO、全部父逐行消费、Owner或模型端点。完整新runner仍需原定唯一实际运行，不能把44例当成这些阶段已通过。
本轮未重解LP、重构候选数值、求新梯度、读取USPS结果或验证收益；训练域、真实外部分布复测、生产采用继续分开。
只读末次并发file_info中pinned_inputs.py一次返回INVALID_ARGUMENT；原响应保留。随后同路径同工具单次正常只读得到原size/SHA/version，未切路径／权限，未修改候选。
审阅结论适用于上述freeze；任何后续字节变动须以新身份说明，不能沿用此结论。
