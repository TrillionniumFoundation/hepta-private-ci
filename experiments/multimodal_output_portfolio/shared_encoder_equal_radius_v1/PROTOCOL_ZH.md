# 固定方向菜单的执行与保留合同

状态 SOURCE_ONLY；作者没有 import 候选、运行模型、调用 solver、作区间数值入口或派 H。唯一未来派发者为 `/root`。这是一份新实验源码和精确请求，不是旧 shared32 或旧40端点的重跑。

## 1. 新目录与输入

独占新 root/key：`/home/qian-qi/ndu-shared-equal-radius-282018-v1` / `ndu-shared-equal-radius-282018-v1`。目录已存在即拒绝，不覆盖、删除或复用其中结果。旧 shared encoder、旧 endpoint enclosure 和既有 Python 环境保持只读。

`INPUTS.json` 的 17 个定名旧文件包括：原 shared RESULT、PUBLIC_INPUT、两份初态 f64le 和两份 manifest；原40端点 RESULT、MENU、SOURCE_FREEZE、八份初态 case。全部使用实际归档里的 size/SHA256 与九字段 metadata（PUBLIC 保留原有六字段子集）。没有猜测 metadata，也不把这次新读取称为历史读取。

输入的关键整件身份：

| 原件 | bytes | SHA256 |
|---|---:|---|
| shared RESULT | 573706 | 2c7597edf3efe688639c9870dfd25f20b24d5032cb1e8aef7da08fd9f487bce2 |
| PUBLIC_INPUT | 5492 | aaf798b24d6b03b1e3b16c2a2df55dad2a8d1b173211f8ef825636b7729b19dc |
| 已完成40端点 RESULT | 1524548 | fe89f95031cc25bc10926f6872a89f14bdf8affaa0198db4c128c7e2465d2342 |
| 原 shared collection index | 132313 | 681fe6854805c96e291e50cfa05f1c5b4572e1e98dc9b643f9a46043f40a2b40 |

每次原文件读取前后核 fd、path 的完整 metadata，读到 EOF 并核整 hash。执行收口重复核实际成功读过的17件和部署源码。只读取指定路径，不扫描其他任务目录，不访问凭据或网络。

## 2. 源码与运行环境

原 SharedEncoder、config/data、完整 Profile/model/solve/waterfill/scalar_control 全文原字继承；不部署或调用原 training.py、bridge.py、FD、alpha augmentation。四个 P160 interval core 原字继承 `0e6e54be84514b7046a73884140ed557b58ab2e7`。旧 `endpoint_gain.py` 原字复用其 compare/average；其旧40菜单函数不会调用。

Torch 运行时读取器逐字来自已执行 full20。解释器是 `/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python`，以 `-I -B -S -c <OWNER.py全文>` 启动。Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5 和原 distribution 版本/路径严格绑定。CPU 单线程，interop=1，deterministic algorithms=true；没有 GPU、安装、下载、编译或 child。

五件 Python/venv/libc/libm/loader 原件和四件 Torch/NumPy module 原件在前后整 hash 核验；其余当前 module/map 文件只作实际路径及 metadata 观察。`complete_transitive_byte_closure=false` 始终保留。动态 maps 文本可因合法模块加载不同，不要求逐字相同；已加载 route 和文件 metadata 必须保持。

构造两个原模型实例并各设置一次原 seed；构造器初始化产生的随机权重随即被原80 words全部替换，之前没有 forward。每 seed 在初始化后到该 seed 所有 forward 结束之间核 RNG 状态不变。16 次候选参数赋值是独立候选部署，不是 optimizer 训练更新。

## 3. 固定完整菜单和计量

| 项目 | 完整成功时次数 |
|---|---:|
| 原模型构造 / manual_seed | 2 / 2 |
| 原初态参数赋值 / 新候选参数赋值 | 2 / 16 |
| 新候选记录 / raw80 文件 | 16 / 16 |
| B1 encoder forward / 返回 | 64 / 64 |
| Linear forward / 返回 | 192 / 192 |
| 源级 weight MAC / bias add | 4224 / 896 |
| 源级 tanh 元素 / sigmoid 元素 | 384 / 512 |
| 原控制 solve / 返回 / 原域接纳 | 64 / 64 / 64 |
| 新 P160 pass / 返回 | 64 / 64 |
| 残差包围已有 root centers | 320 |
| q / z / alpha 区间偏导 | 1280 / 256 / 256 |
| 复用初态区间（不同原件） | 8 |
| 新初态 forward / BP / FD / 原菜单重放 | 0 / 0 / 0 / 0 |
| 方向对 context / split 比较 | 32 / 16 |
| 初态 context / split 比较 | 64 / 32 |
| train-only 接纳记录 | 16 |
| 范数 Fraction→F64 / math.sqrt | 6 / 6 |
| ldexp / proposal scale divide | 8 / 16 |
| 坐标 proposal mul / add / subtraction word | 1280 / 1280 / 1280 |

这些是源码层计数，不是 BLAS 硬件 FLOP、解释器全部整数指令或全部 OS I/O。模型 forward、solve、P160 各有独立 started/returned 事件；日志写失败与调用前后 checkpoint 失败保留真实前缀，不把 intent 当返回。

每个原 solve 的独立原帽：outer≤256、line bisections 40、完整函数评估≤10753；每次完整评估五个 root，每 root≤64更新/65残差评估。64个solve的源码最坏上界：688192完整评估、3440960 root calls、223662400 residual evaluations、220221440 root updates；这些仅是保守源循环界，实际发生量以各原 `counts` 为准。一个绝对时钟覆盖全部64个solve与区间，不为每case重置。

P160 每端点固定34次 exp_interval、68次 exp端点级数、2176个 Taylor 项、6次 log1p_unit、384个 log级数项、11次区间 sqrt、22次整数 isqrt、28个完整方差对。64端点因此分别为2176、4352、139264、384、24576、704、1408、1792。源级整数操作另受同一个2,000,000 cap约束；到帽即失败，不扩预算。求根是原64个solve中的计算，P160只包围返回中心的残差，不新增求根。

## 4. 有界资源

H=900秒、CPU100%、memory=2GiB、nice15。统一科学绝对截止 `BEGAN+780s`，普通收口至 `BEGAN+840s`，bootstrap最后收取至 `BEGAN+880s`。保留原shared科学780秒预算，不使用本次已执行初态40菜单的时间额度。

stdin≤1MiB；源部署和 bootstrap 保留另有原2MiB/3MiB帽。runner累计读取≤2GiB；单件默认读取≤16MiB；完整 runtime 读取与 source/input 重读均计入。正常输出≤256MiB，失败收口另留16MiB；单件输出≤16MiB，TRACE≤8MiB/4096条/每条≤1MiB。bootstrap再读所有定名产物，单件≤16MiB、合计≤512MiB，与runner读字节分开报告。

长度诊断 Exact：200000操作、normalized≤8192bits、raw≤32768bits、sqrt外向格点128bits。P160：2,000,000 Work调用、整数≤4096bits、P160、exp32/log1p64，原 core 计数/检查位置不改。JSON/hash/metadata、Torch内部及原solve内部不冒充由这两个整数计数器穷尽；由总时钟、内存和各自原工作表约束。

## 5. 执行顺序和失败保存

OWNER 先验源/payload hash，create-only新root，保存自身全文和原PAYLOAD，逐件物化并只读化source，再保存RUN_INTENT。随后只有一次 `radius_run.run`。原开始回执及 H uint64 必须先完整保留再无损解析；未知状态只观察原 job，不改key重发。

runner先保存 source/input/runtime身份，再生成并持久化全部16候选；之后按照MENU规定的seed、方向、半径、context顺序完成新64case。每case依次：持久化intent；读取实际参数words/version；B1 forward；固定环境Profile；原一次solve并保存完整返回；若原solve拒绝则立即停止；否则进行一次P160并保存完整28个偏导和5个root记录；最后保存case接合记录。

所有case完成后才执行全部固定比较。不因负值、wrong更优、membership=false或区间重叠而删case、改半径或重试。仅数值/资源/身份的真实失败停止未开始的后继；已完成case原件保留，未开始ID明确列出。原solver返回的首错先登记，再保存该返回，后续写出/close/fsync错误仅追加。非有限浮点诊断若不能写标准JSON，会以原64-bit word作 failure-only 表示并维持失败，绝不把它替换成可继续计算的值。

合计299个成功runner输出：32候选文件、64×4case文件、11个全局文件。每个完整case的solve/full interval单独保存；RESULT只汇集接合和已保存文件，不复制整个迭代trace。失败中未返回的interval局部root_records不承诺已持久化；外层强制终止也不承诺最终receipt存在。保留届时已有TRACE、源码、输出前缀与原H，不虚构完整结果。

结果快照排除自身写入，最终物理hash与metadata由BOOTSTRAP完整读回拥有。IO_AUDIT快照排除自身和RESULT后续写入。首错不会被close/fsync的后错替换。

## 6. 接纳与不扩大的范围

H0、durable完整双EOF、完整源/运行时/输入前后核验、299个产物、全部固定计数同时成立才可认为本有限菜单完成。这里只固定了候选实验，不预填未来 complete 或 Root accepted。

train 接纳使用原两train context的真实初态包围与新P160界；要求 `Lnew > Uold + Gamma_old_upper` 才声明两个固定目标优化值的严格提升。保存策略值差另列。eval不参与选择、全部保留；不称新heldout。没有模型自动更新或胜者自动部署。

本任务没有实际全80参数梯度包围、真实网络算术包围、外部生成质量校准或普遍训练收益。部分二进制库身份和实际动态route的观察不能改称全Torch传递字节闭包。既有原负实验、old40的严格区间和历史失败保持原身份。
