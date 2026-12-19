# Caption → image-feature：自然资产与独立数据准入草案

## 状态与范围

这是只读来源审计和前瞻设计，不是已经可运行的实验 manifest。配套
ASSET_ADMISSION_DRAFT.json 中的 null、空 split ID 列表和 admitted=false
必须被执行器视为未完成；不能默认补成成功。
本次没有下载模型/图像、读取模型张量、生成自然样本或训练。
后续按 root 明确窗口完成了一次有界 H native 只读缓存元数据查询，原件见第7节。
FINISH 纯工程 gate 的成功也不能替代本文件列出的自然数据与模型准入。

当前建议的最小实质研究是：固定真实 caption 输入、MUNI text posterior 与
image flow，学习何时继续 Euler 计算、何时花费已声明的 field 完成输出。
输出先限定为 768 维自然图像特征。它与原147参数标量 T/A/I/V 工程图不同，
不以可训练 decoder 自己的 sigmoid 值作为质量目标。
它尚不包含自然图片渲染、声音/视频输出、全模态联合训练或 Hepta core 替换。

## 1. 已固定的模型接口与尚未取得的资产

官方 MUNI 源固定为 581bcab7921f2046342c294dc4559c806d5e301c。
scripts/data_prep/image_text_audio/features.py 明确使用本地
SentenceTransformer，dtype=bfloat16，eval/inference_mode；
encode 设置 convert_to_tensor=True、normalize_embeddings=False，
随后转 F32、按发布的 text mean/std 标准化，要求有限 N×768。
源没有显式传 prompt，因此模型默认 prompt、tokenizer、pooling、
Dense 层和截断配置都属于必须固定的资产，不能凭习惯加入 query 前缀。
数据配置指向 embeddinggemma-300m；同维度的 CLIP text 或新
EmbeddingGemma2 不是这个已训练特征基底的替代品。 [S1,S2]

候选公开资产 revision 为
google/embeddinggemma-300m@57c266a740f537b4dc058e1b0cda161fd15afa75。
这只是明确的新资产选择，不证明它与作者当时未记录 revision 的本地目录
逐字节相同。需保留这一历史身份缺口，并做明确的固定管线相容性验收。
公开页面允许列出文件，但文件访问要求正常账户接受 Google 模型条款。
当前任务未查询账户许可状态，也未访问受限文件。 [S3]

| 已公开列出的项目 | 页面显示大小 | 当前准入 |
|---|---:|---|
| 主 model.safetensors | 1.21 GB | 无原始 bytes/SHA |
| 2_Dense、3_Dense 权重 | 各9.44 MB | 无原始 bytes/SHA |
| tokenizer.json、tokenizer.model、tokenizer_config.json | 33.4 MB、4.69 MB、1.16 MB | 内容未读取 |
| model/config/modules/pooling/Dense 配置 | 小型 JSON | 内容未读取 |

上述下载量约1.27 GB，来自有舍入的网页大小，不能充当精确预算上限。
300m 是参数规模，不是下载只有300 MB；运行 BF16 也不改变远端文件大小。
配套 manifest 枚举16个待固定文件，但尚未证明这是最终依赖闭包。
不下载不需要的 notebook/README 才是后续精确 allowlist 的目标；
是否存在额外模型自定义代码或文件依赖需从配置正常读取后判断。

官方 requirements 的候选依赖含 sentence-transformers5.4.1、
transformers5.4.0，其他依赖也必须进入新 hash lock。
现有纯 Torch 工程 lock 并不包含这个文本特征管线。 [S4]
BF16 文本入口、F32 MUNI 和现有 CLIP 精度在目标设备上的配合尚未验收；
不能静默改成量化、另一 dtype 或另一 tokenizer 后沿用旧身份。

原 MUNI checkpoint 与 CLIP 目标权重已有项目固定字节合同，见 JSON。
现在仍需真实加载并核对 text encoder 的 state-dict 全覆盖、shape、
参数/张量计数，以及 text mean/std 的原始和张量哈希。
这与已完成 image 子集或 synthetic component 验证是不同的准入环节。

## 2. 外部质量的确切含义

候选主要分数为反标准化后的生成向量 y 与固定目标 CLIP ViT-L/14
向量 t 的 Q_cos=(1+cos(y,t))/2。目标图像只进入训练 loss 和评估，
不得进入 caption encoder、posterior、hazard 特征或在线决策。
模型不能通过改变外部 scorer 或其目标来提高报告分数。

官方 MUNI docs/data.md 区分 ViT-L/14 特征基底和另一个用于论文
CLIP 指标的 ViT-B/32 编码器。这里是固定 L/14 feature alignment，
不称为完整官方 CLIP 指标，也不证明图片真实性、可渲染性或人类质量。 [S5]
cosine 不约束向量范数。需同时保留原始 norm、非有限/零范数失败规则；
可预声明额外有界 norm 分数
exp(-abs(log(||y||/||t||)))，或独立质量 guard。
该候选尚未替换主要目标；阈值不能在 IID/OOD 结果打开后选择。
目标 norm 同样不能提供给部署 hazard。

原始 bytes、preprocessing、resize/crop、图像色彩通道和目标 feature dtype
须一起固定。不得在生成器训练后重新拟合 scorer 或更新 target features。
若以后要证明自然图片质量，必须另行固定实际 renderer 与外部评价协议。

## 3. 小型、可审计的自然图文来源

首选候选是官方 COCO 2017 validation 图像与原始 captions/instances：
官方下载页列5K图像、约1 GB；完整 train/val annotations 约241 MB。
官方还提供按文件访问的 GCP bucket，可避免为少量样本重复搬运整包。 [S6]
这些仅为公开标示量；还没有本任务的精确 archive/member bytes、SHA
和图片清单，不能用第三方镜像摘要冒充官方固定身份。

COCO annotation/website 为 CC BY4.0；COCO 不拥有图像版权，
图像使用须按官方链接的提供者条款及具体许可/署名信息处理。 [S7]
不能把所有图像直接标成 CC BY4.0。后续元数据准入保留每个 image_id、
原始 filename、caption id、license id/URL 和 attribution。
本草案不替用户接受新条款，也不推断当前账户已经/尚未获得许可。

2017 与2014是同一图像池的重新划分；官方 MUNI 评估使用 COCO 2014
validation。新 controller split 因此只能声称控制器层面的新划分，
不能声称这些是基础模型从未见过的图像。 [S5,S6]
原8张自然图像只作描述性管线 pilot，不进入新的泛化结论。

## 4. 切分与最低有信息量的规模

以下是资源规划，不是已观察可用数量，也不是效应显著性的保证：

| 互斥 image/duplicate groups | 规划数量 | 用途 |
|---|---:|---|
| train | 1024 | 只拟合 policy 或训练期标准化 |
| validation | 256 | 固定 checkpoint/价格或 Pareto 选择 |
| fresh candidate evaluation | 512 | 前瞻候选接受/回滚，按预声明 alpha 规则 |
| untouched IID report | 512 | 最终只读报告 |
| OOD target | 512 | 预声明组合/来源偏移，实际数量待元数据核对 |

总目标2816组可作为5K池内的预算规划；许可、坏文件和去重可能减少它。
所有同一图像的 captions、resize/crops 和近重复必须同组。
主 caption 可候选采用最小 caption annotation id，在质量计算前固定；
训练使用其他 captions 时仍不得跨组。要先冻结真实 ID 清单和清单哈希。

随机拆分不是 OOD。可用 annotations-only 的对象共现/组合规则形成 OOD，
但规则、满足条件的实际数量及训练侧隔离必须在看生成质量之前冻结。
若计划512组不满足，先修订规划与协议，不能按质量结果挑一个更有利集合。
另一个完全独立来源是更强的外推检查，但需独立取得资产与许可，当前未具备。

多 world/多 seed 不能把同一张图伪装成独立数据样本。
报告以 image group 为单位汇总，再区分数据间方差与 world Monte Carlo
方差；条件动作枚举只消除同一 world 内动作抽样的方差。
配对 common random numbers 保持各臂边际；差值方差取决于协方差，
可能降低也可能增加。

512组是开始测较大差异的规划，不足以保证任意微小提升。
例如把 utility 归一到[0,1]，配对差值在[-1,1]，
双侧 Hoeffding 半宽为 sqrt(2 log(2/alpha)/n)，
alpha=.05、n=512 时约0.120；多重比较还要更保守。
这是范围界的说明，不是本数据的功效计算或已经通过的置信检验。
必须声明 finite-corpus 目标与抽样/随机化设计；确定性的可复现 hash split
本身不证明对未知自然数据总体的无偏或独立抽样保证。

## 5. 真正的 policy-only 学习与对照

固定 backbone、world 生成律和外部 Q 后，对每个世界 W 构造
所有合法停止终点 R_tau(W)，训练目标为
J(theta)=E_W sum_tau p_theta(tau|已付费前缀) u_eta(R_tau(W)-c)。
采用固定 joint-root eta 和 center；不要把它改写成平均每 prompt CE，
也不要给这个目标加入不需要的 Z 比率估计。
固定 bank 上反复训练是明确的有限经验风险目标，不声称每步都是新鲜总体梯度。

停止之前只有一条 CONTINUE 前缀，因此可对动作条件期望精确求和，
无需为 hazard 新建指数分叉树。独立的 posterior/flow noise 与数据方差
仍然存在。训练可用未来终点算 loss，部署 hazard 只能用当前已经支付的
观测与预算，不能看 target、未来 velocity、未来 terminal quality 或
offline evaluator 的最优 stop 标签作为输入。

FINISH 必须真实完成剩余区间；例如同一个已支付 field 可构造
y=z+(1-u)v 与 z_next=z+(u_next-u)v。是否能合法复用必须由实际 adapter
的 cursor、CFG4两次调用和 paid-cache 记录证明。
末段 CONTINUE=FINISH 时强制完成，无虚构 policy factor/费用；
u=1 不再支付额外 field，反标准化/输出处理费用另计。

必要对照包括同一冻结 law 下：
- 均匀 Euler 的固定 NFE 曲线及与 learned 最大预算相同的完整轨迹；
- 在独立 validation 选择的最强固定 stop，而非只取任意弱步数；
- 需要匹配期望成本时的数据无关固定 stop 混合；
- 初始时刻直接 FINISH 的真实廉价方案，不假扣没有运行的 policy 费用；
- 可复现后才加入 FastFlow；当前官方代码源为空的证据仍保留为 pending。

成本价格/质量门槛须在结果前固定，或预声明完整 Pareto 后仅由 validation
选择。若 joint encoder/core/decoder 以后开放训练，需要新的真实梯度、
scorer 固定及 fresh candidate gate；L1 未取得正提升不禁止有针对性的 L2。

## 6. 资源：能计算的公式与不能承诺的性能

已固定自然 pilot 的公式给出下列 counted dense MAC；这是代数计账，
不是实测 FLOPs、延迟或新模型已经执行： [S8]

| 操作 | counted dense MAC |
|---|---:|
| 一张图的 CLIP ViT-L/14 target | 81,012,768,768 |
| MUNI conditional field / world | 69,206,016 |
| MUNI unconditional field / world | 68,026,368 |
| CFG4 一次 field 两次网络 | 137,232,384 |
| 25次 field / world | 3,430,809,600 |

text MLP 即使看起来同形，也要先绑定实际加载结构才能继承计数。
EmbeddingGemma 的 token 长度、attention 和特征提取成本尚未知，不能省略。
target CLIP 是 offline 准备成本；部署只给 caption，但端到端研究总资源
仍要记录 target 提取、cached encoder、bank 构建与真实 controller 调用。

离线枚举全部停止输出通常比学到的在线早停策略花更多计算。
若每个 cursor 的同一 paid velocity 被共享，构造 continue/finish 不要求
重复 backbone，但还需支付全部离线 prefix 和所有候选输出处理。
分别报告实际 batch calls、sample NFE、理论 MAC、峰值内存、传输/缓存、
controller/decoder 操作与实测 wall time，不能将 skip NFE 叫零计算。

Colab/Kaggle 仍优先。当前原 Colab 科学请求保持独立身份与资源对账；
本任务没有重放它、改凭证、分配新 runtime 或探测账户。
Kaggle 尚无本任务已观察的 credential-ready 证据。
大型资产与源恢复由 root 单独协调，已发生的 SSH255 不能被猜成模型错误。

## 7. 已执行的一次限定缓存元数据查询

原始 job 1a2849b2352-774e-2634、key caption-cache-metadata-20261217-v1
已经权威 succeeded/exit0、无 timeout；stdout1830B/stderr0均完整 EOF。
它在已配置 rog 上用 Python3.14.4、单CPU affinity[0]、256MiB、
CPU8/9s 与外层10s限制执行；脚本用时0.006831s，不等于传输总耗时。

该 native 进程的8个指定路径环境键均未设置；
默认 HF hub 下 exact models--google--embeddinggemma-300m 目录不存在。
已知 ndu-cloud-v2-20261214-v1 任务树内，只读两层相关目录、
672个固定文件候选，没有找到本任务所需的文本 stats、COCO annotations
或 embeddinggemma 目录。错误0，没有下载、联网、凭据读取或模型加载。
这只证明明确列出的查询范围缺席，不能推广成全机无资产或账户无许可；
native 进程未继承这些变量，也不证明其他 shell/任务从未配置过它们。

完整原件绑定在 actual_evidence.json Git blob
edb07aaaaaaa5851ad7578863051662804cae68f：
源码382b66bbc29564e92857f096c28a640c6e4ccc7c、
stdout5df5a67c1d8856aaba82c1eb6322da0373fc64db、
status82588beb5120633dd9a316b68915330b1367400a、
raw read978f1cf0615fbb351fa7d5547c4efce2594c7ec5；
实际 stdout 与 raw read 的十六进制逐字节一致。H窗口已释放。

## 8. 从草案到可运行实验还需要什么

正常资产准入先完成固定文件许可/身份、text 全路径、依赖/设备精度验证、
官方数据 metadata 与真实分组 split、外部质量/价格/对照冻结，
再执行实际 Euler adapter 的小工程 gate。
之后才能在已批准资源合同中构造自然 bank、训练和一次独立评估。
每项失败保留原始 receipt；不为了得到正结果改变冻结 heldout 或重复原请求。
本草案提供下一步可核对的字段和规模，不把上述未完成事项报告为闭合。

## 来源身份

- [S1] [MUNI features.py @581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)，Git blob0671928b5a13723f982926d2ea6bbde3e8ce2ca3。
- [S2] [MUNI data config @581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/data/image_text_audio.yaml)，blob377b6b78870ac1043c01b237bc406924af45d24c。
- [S3] [Google固定revision公开文件列表](https://huggingface.co/google/embeddinggemma-300m/tree/57c266a740f537b4dc058e1b0cda161fd15afa75)，2_Dense、3_Dense、1_Pooling目录也已只读核对；未读取 gated 文件。
- [S4] [MUNI requirements @581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/requirements.txt)，blobd5dd44292e780ca8b0622a54efc2abf40e96a106。
- [S5] [MUNI data preparation @581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/docs/data.md)，blob6519319e2906e205abfc9933ceac1571f3cc6c12。
- [S6] [COCO官方下载说明源](https://github.com/cocodataset/cocodataset.github.io/blob/master/dataset/download.htm)，实际读取blobb75be340244caff18f8f50fdb885d7c5e9e49ddf。
- [S7] [COCO官方Terms of Use](https://cocodataset.org/dataset/termsofuse.htm)，官方Git源blob70b68cd7e22da5fcc90b0c32455ddf789050e53d。
- [S8] 项目固定quality_contract.py，blob3483f8f79bc9b66949f51962c85ebb1925ed2df7；算术重算只用BigInt，没有启动科学进程。
