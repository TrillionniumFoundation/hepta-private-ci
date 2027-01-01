# Joint76：64 条未用于候选设计的新输入，固定后续保持验证

状态：仅源码和协议准备。没有运行本文任何新 Python 模块，没有 AST/编译、分词、模型初始化、forward、数组解码、资格测试、云派发或数值筛选。原 joint76 候选和原 native88 源码均未修改。任何执行由主线程完整审阅后，经正常 HeptaRuntime 路线单次派发。

## 1. 唯一对象和问题

固定已存三行 F32 绝对输出头权重，行号 `[0,2502,4797]`，1536 B，SHA256
`3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7`。
本轮不构造权重、不调用求解器、不重新 RNE、不调 reserve、不改保护门，也不回放原88次 forward。

要回答的有限问题是：在预先写定的64条新输入上，原父模型和这一既有候选的下一词分布、argmax及三个编辑 logit 的实际变化是什么。原76列约束的成功及原64条已曝光保护输入的成功，不自动回答这个新问题。

`NEW_RETENTION64_PROMPTS_V1.json` 固定8个类别，每类8条原创确定性文本，共64条。文本先于本轮输出冻结；作者已经知道旧候选结果，所以这不是 data-blind 研究。这些文本不是概率 iid 抽样，也不证明 OOD、预训练未见、总体泛化、全部知识保持或概率置信。类别只是预声明覆盖标签，不在见到结果后挑选或排序。

## 2. 输入冻结、一次分词和泄漏拒绝

固定 tokenizer.json、tokenizer_config.json、官方类源码、Python/NumPy/Torch/Transformers/tokenizers/safetensors版本。依原已成功官方 loader 合同，使用 CPU、F32、eager attention、单线程、batch1、use_cache=False、温度1；不使用 processor、采样或 generate。

新64文本各 encode 一次、decode 一次；不自动 BOS/EOS、无 prefix space、无 token cleanup。必须逐字 roundtrip；每条8至32 token，所有 token 在1..50303，EOS=0不得作为输入。分词和全部去重成功后才允许构造模型；一次分词失败不重试。

`PRIOR_EXPOSURE_V1.json` 是两个固定科学 JSON 的**输入元数据投影**，保留全部152+88=240条 forward 输入记录及其来源，合计76个不同 token 向量。来源：

- 原 KL 科学 RESULTS：509760 B，SHA256 `6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e`。
- 已完成 native88 原科学 JSON：268425 B，SHA256 `9668fdf1a07032ece2fe8d4d52d5f1cd00b34eee46ea93cd9a2a059a5a11a0f0`，Git blob `fc74f09287d703f1fcf0c6a91267073aaeaacc11`。

这里覆盖上述原件保存的所有完整 forward 前缀，包括实际递归生成过程的调用前缀。已停止于 EOS 的末端扩展包含0，与本轮无0 token输入不可能完全相同；包含EOS的8-token窗也不可能与新输入相同。不要把这份已知来源 roster 宣称为所有其他研究或预训练材料的穷尽目录。

严格 syntactic 拒绝规则：新旧完整 token 向量相同；一方向量完整地作为另一方前缀且较短长度至少4；或存在共同连续8-token窗；新64内部也检查。这里的较短完整前缀规则不是任意4-token共前缀拒绝。词义相似、主题重合并未被证明不存在。

任何一条冲突、长度失败、tokenizer身份失败，都拒绝**整轮**，保留部分分词计数与冲突记录，模型初始化/forward仍为0。不得跳过、替换、重新 tokenize 以挑样本。不同新协议需另立身份；不能把失败输入静默删除后称本轮通过。

## 3. 父子配对和原接口的真实限制

旧 `kl_io.save_npz` 的 stage 上限是32行；旧 `NativeEvaluator` 每个 stage也上限32。原字节均保留。新 caller 创建四个顺序执行并关闭 hook 的 evaluator，仍是**一个模型**：

1. parent_a：新输入0..31。
2. parent_b：新输入32..63。
3. 单次安装既有三行绝对候选。
4. candidate_a、candidate_b：完全相同两组输入。

四个 evaluator 的 legacy tag 分别复用 `parent_new32,parent_new32,kl_new32,kl_new32`，每个32调用，文件在不同 create-only 子目录。legacy tag 不表示本轮调用旧32输入。每个包内 call_id 为1..32；全局记录明确 capture、role、global_call_id=1..128，避免把局部编号误当唯一全局编号。

全轮恰128 forward；每条长度记为n_i，S=sum n_i。512≤S≤2048，完整位置计数恰2S≤4096。每个 evaluator 的位置cap=1024，所有调用之前另核全局128/4096门。分别记录 attempted、invoked、returned、validated及各自输入位置数；位置是提交的token长度，不是硬件浮点运算数量。

父模型64次新输出全部新算；不使用旧NPZ、旧cachedhidden或旧logit替代新基线。候选每次必须与相同prefix的这次新父hidden逐位相同。父/候选 complete vocabulary logit均保存；不得只保留三个编辑坐标。

## 4. 科学门和完整测量

每条输入直接用完整F32 raw输出比较所有50301个未编辑坐标的字节；发生差异视为完整性/范围失败，不能把它当仅三行编辑而继续套界。hidden不一致同样失败。

复用已审 `kl_metrics.measured_retention`，三个编辑坐标以 F32→Python float 的精确提升，再构成 Fraction 精确相减，保留：

- 三个有符号原生差值、最大绝对差；
- 原门 `max abs difference <= 1/5000`；
- 全50304词表 first-maximum argmax是否相同；
- 逐输入联合保持门及已有 exact oscillation²/8 点态 KL 上界。

新 `retention64_metrics.py` 额外从完整词表计算方向 KL(parent||candidate)。两侧分别F64稳定logsumexp；使用中心化原logit减log归一化常量构成logprob，避免先对下溢为0的概率取log。每条两批50304项exp、两次F64归一化和log、一次完整词表KL求和。全轮128批exp/6,438,912个exp参数、128归一化、128scalar log、64 KL和。保留exp下溢计数、负舍入KL，不截成0。

这个 KL 数字是实际完整词表上的**近似统计量**，没有严格exp/log区间或总体误差条；不把它当真实softmax严格验收，不设事后KL阈值。精确1/5000和argmax门独立保留。

所有64项都要报告，包括失败项。只要来源、hidden/outside、128次完整记录、恢复等完整性条件成立，64项中有不保持也必须 `completed_negative`，正常exit0并保全数据。它是完整的负结果；不能改门或重试。结构失败、非有限输出、缺调用、token冲突、超预算或恢复失败为 `failed`。

## 5. 状态与来源

模型checkpoint只load一次，复用同一 `greedy_loader_compat` 的严格官方head-key映射。完整父state的76项身份必须等于旧native88记录；未绑定的权重不能载入。对同一 `MODEL_CONTEXT_V1.json`：

- 父before和父64次after严格一致；
- 安装后完整76项必须等于旧冻结候选state；只有lm_head.weight的固定三行被替换；
- 候选64次after不变；
- finally恢复完整原父head，再核全部76项恢复。

正常成功共5次完整state哈希。失败路径能进入finally时照样尝试恢复并保存部分cost；不能保证被OS硬杀、机器断连或资源耗尽时完整恢复/完整JSON。owned child终态和UNKNOWN由outer实记，不靠“没有返回handle”推断没有计算。

四份资产（模型、tokenizer、tokenizer_config、候选rows）执行前后全SHA；所有源码/data前后全SHA并核实际import路径；官方软件/类源码前后核验。I/O字段是显式helper的逻辑计数；第三方loader/mmap内部系统调用未逐字节插桩，整child成本仍包含这些真实工作。read返回的字节先记账再退出with；close失败不能漏掉已返回字节。

Python审计hook阻止网络、子进程和已绑定输入/源写入，并限制权重路径；它不是恶意代码安全沙箱，也不是OS/原生库网络隔离证明。

## 6. 有界一次执行器和正常资源接口

`retention64_outer.py` 只创建一个 owned子进程：
`python -I -B retention64_driver.py --inputs PATHS --inputs-sha256 SHA --freeze-sha256 SHA --out NEWDIR/science`。
它不下载、安装、plan、execute、collect或复用任何未知进程。

外层自身500/510 CPU秒、8GiB AS、1CPU、nice≥15、FSIZE32MiB、NOFILE128、CORE0；子进程450/460 CPU秒、同AS、480 wall秒。AS是虚拟地址限制，不是RSS上限。正常终态若在deadline之后才被观察也失败。固定≤12000次poll、一次SIGKILL owned group及已审5秒bounded reap；不碰旧UNKNOWN。Popen attempted没有handle时，terminal UNKNOWN、完整CPU/RSS为null，保留已观察代价。

outer的550秒包括源码准入、owned child、cleanup、全归档。正常运输层另最多30秒复用/取得固定资产；合计≤580秒后留正常600秒profile的返回余量。outer不是完整运输成本；transport wrapper必须另留自己及下载/归档外壳的完整时间与费用。

source-only交付并未调用任何provider。主线程后续须沿同 `public-ml-600s-work1g-art32m-v1` 正常入口绑定本包freeze、runtime、四资产路径/URL及最终 executable source≤262144 B。现存同SHA资产优先复用；不得无条件重下载；资产缺失/身份不符不触发自动安装或换环境。旧native88的21源不改，本轮没有调用其perform。

## 7. 完整原始产物

详见 `ARTIFACT_BOUND_V1_ZH.md`。四个NPZ采用原 deterministic ZIP_STORED/NPY v1输出，每包32行的logits、hidden、call_ids共三数组，四包12数组。原始payload恰25,822,208 B，四NPZ总≤25,825,000 B。

outer保留所有观察到的raw输出及失败记录，再写ZIP_STORED完整归档，含完整源/data的有界压缩SOURCE_BUNDLE、freeze和成员manifest。它不解码NPZ、不重算模型。归档≤30MiB，external receipt≤262144，二者和仍<32MiB。每个raw成员、总bytes、完整archiveSHA和所有源/input前后身份保留。归档失败不得把科学child已完成的历史改写成未执行；两者状态分列。

本轮不请求额外通用资格suite。待主线程及独立peer静态审完，任何新增最小控制或唯一实际派发由主线程决定。准备代码不是已通过测试，更不是模型保持结论。

## 8. R1 最小静态修补

V1原23件/tree 2c8417a78f004c4768957e05cf55726a98d6a368原样保留，未执行科学。完整raw扫描只在全部目录/文件通过且所有身份读回后令inventory_complete=true。任何oversize、未知文件/目录、总量或hash错误使其false；如果仅能封存已收齐子集，manifest明确partial，并列扫描错误stage/type，不能固定声称全raw已保留。科学完成与transport完整性分列；成功准入另要求inventory_complete。

fixture内历史check_scope的152表述仍原字节保存；实际执行已经按固定PRIOR_EXPOSURE的152+88=240记录核验，并非只检查152。此修订不动64文本、去重规则、任何模型调用或验收门。RESULTS中的io是序列化前快照，不含其自身最后write/fsync/stdout；这些实际工作包含在父wait4总成本。
