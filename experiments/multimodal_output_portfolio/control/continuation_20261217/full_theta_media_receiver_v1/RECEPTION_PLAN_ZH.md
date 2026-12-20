# 全θ实际媒体：独立数据接收阶段 3

## 状态和固定范围

这是静态执行包，尚未运行、import、AST或compile；没有H、模型前向、VJP、优化、NDU求根或ref操作。ROOT唯一审阅和执行。原科学的111件119505796B及其manifest不变；新接收的原bank145件1789527B也全部按旧原针前后核验。新的ROOT_RECEIVED（631B，SHA acb4df9a9108460a03f55b9d7d6883427c9a8deba8194881b4539e3e2af1e448）只证明纯transport677项metadata检查，本程序不把它说成已做codec或quality。

本包填补前两阶段明确留出的“保存score和feedback是否对应实际媒体与原targets”边界。不会重算模型的head tensor，也不会从实际质量选择一个新候选或修改原selected=null。

## 最小、完整且提前固定的菜单

- 独立decode全部16context×4modality的64份原target。
- 处理baseline/mean/NDU各train/eval共48棵完整hot/baseline ZIP；每棵76媒体，分别19文字、19图片、19声音、19视频。
- 对3648份hot媒体独立decode、重算exact target quality和16个F64 feedback词。共58368个反馈词逐字比对TREE及CALLS；新decode总数为64+3648=3712。
- 32份cold ZIP与对应已核hot ZIP独立比较完整bytes，目标是同一context的同一固定target。整个TREE/CALLS/media全部字节相等，纯函数decoder/quality/feedback在同一输入上输出必相等，因此2432个cold媒体结果继承。它们不计作新的decode调用。
- 总计验证原6080个媒体的结果；原producer的6080 decode/quality/feedback和其他callcounts作为原记录单独保留，绝不混入接收器计数。

这项复用规则在运行前冻结，不根据实际质量挑样本，也不只比摘要。hot每份都实际decode/score，不以另一个包的bool替代。cold自身和对应hot的完整原件再读、再比较。输入媒体的64份损坏版本只核bytes，不新增无关decode；encoder/provenance仍沿原范围。

## 独立格式解析

源码不import原codec。文字严格UTF-8且最多63字节；保留空文本valid但结构不完成、无效UTF8及超过EOS范围的原status。图片仅接受原32×32 RGB8 PNG：完整三chunk、CRC、原header、bounded zlib输出3104B、filter0和无尾部。声音验证原RIFF/WAVE、fmt、mono16kHz、16bit、16000个signed samples。视频逐层解析RIFF AVI的hdrl/strl/avih/strh/strf、四帧movi和固定idx1，逐字段验证尺寸/时序/偏移，再把bottom-up BGR转成top-down RGB。无外部播放器、ffmpeg、图片库或命令。

所有实际payload的bytes/SHA、decode validity/status、结构完成性与原TREE和CALLS分别核对。检查现有合法媒体，不生成破坏输入、故障注入或利用样本。

## 原quality的精确重算

文字质量仍是原UTF-8**字节**Levenshtein score：1−distance/max(1,len(output),len(target))，并不替换成字符或语义评分。使用独立一行原地DP，所有距离为整数。

图片和视频质量为1−整数sample平方误差/(长度×255²)；声音使用65535²。逐sample整数累计，然后Fraction化简。所有3648个exact pair与原payload和quality call全等，不能只核小数近似。无效输出质量仍0；targets必须原codec有效。没有修改共同joint payoff、费用、Q32或32κ。阶段2已有的leaf-score→NDU证书链，可以在本阶段正常验收后把这些保存score绑定到真实媒体/target。

这些是原固定质量代理：字节编辑或样本MSE。通过不证明自然语言语义、长视频任务质量或总体泛化，也不自动部署。

## 原feedback的F64运算顺序

原科学进程记录Python3.12.3，实际接收环境静态metadata为CPython3.12.16。不能直接用宿主默认sum冒称复制原版本。

已从官方 python/cpython 的 v3.12.3 读取 Python/bltinmodule.c，完整字节pin为Git84fbc33a48ca61043f111f62946dea956b22c616、93177B、SHA e1acb65d489050a47681a932fd53ead498a7966c1e672605b64fc030d740c9a2。本次完整审的是builtin_sum_impl第2492–2685行，尤其2588–2621有限float分支；未声称审了整份C文件。
来源：[CPython v3.12.3 builtin_sum_impl](https://github.com/python/cpython/blob/v3.12.3/Python/bltinmodule.c)。

receiver显式写出该有限float补偿求和顺序：默认整数零转第一个float，累加时保存补偿，末尾仅在非零有限补偿时相加。不会调用宿主float sum。每个原15分段边界按floor(nk/15)，声音按v/32768，其余按v/127.5−1，再按原分段长度除法；最后附原valid sentinel。所有F64 primitive要求radix2、53bit、nearest，不做FMA或隐式重排。空/无效数据的原sentinel也保留。

将新算16个double按little-endian打包，与原feedback hex逐字比较。这个检验验证保存结果与已审上游数值规则一致；不反向证明整份原Python binary的编译来源或重现模型内部每个浮点操作。若不一致，保留接收失败并由ROOT诊断，绝不自动换算法或容差到“通过”。

## 预算、收据和失败

固定CPU工作90s/wall150s，RLIMIT95/96、alarm155；最大原media32768B，PNG解压最多3105B，RIFF每层最多8件。全部读取≤512MiB，新收据≤2MiB，最多4M checks。fresh数值sample质量运算固定28600320个，feedback terms≤28657776，文字DP cells≤3619728。无网络、子进程或模型依赖，不放宽原科学预算。

PROCESS给出完整一次调用，新输出目录exclusive。普通错误及可捕获限额信号尽力写FAILURE然后抛出；硬kill不能保证收据，ROOT仍须看同一session正常终态、stderr及完整结果。没有新的正常执行证据前，只称本静态包已冻结。v1身份接收器失败、后继v2与阶段2原包全部保留。
