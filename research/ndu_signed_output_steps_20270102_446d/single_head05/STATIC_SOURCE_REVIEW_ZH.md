# M02 单一 F32 头 R1：独立静态源码终核

## 结论

**已完整审阅唯一冻结 R1，未发现必须阻止这一次固定执行的确定性源码错误。** 结论仅为静态实现复核；是否实际派发由根代理执行既有单一 owner 约束。本审阅没有执行 worker、launcher、数值库、模型或求解器，没有读取 H/OOF 数值。

已读 worker 全部 790 行、launcher 全部 185 行及完整冻结清单和执行请求。另以标准库哈希独立核对 16 个 source 文件及 12 个 runtime 文件，全部与冻结 pin 一致；8 项共享输入的身份字段与旧 mixed、rounding 两份 freeze 相同。没有为这些比对读取原特征或 OOF 数组。静态核对时 launcher01、execution01 均不存在。

## 唯一版本

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| run_single_head_once.py | 41,455 | 6871040103a46d75a5aeb941ad6db62f66167fd4ce34ed001b0f7af5fc37fac8 |
| launch_single_head_once.py | 7,841 | 62404c3334fba66b176786a1405de1b340a9d119e8a8c2ca59c5980895b20995 |
| HEAD_FREEZE.json | 22,383 | fdd2ed8cb11200719dd63d117aa142e3abcdfd96439dca6e25344ebb6fd78102 |
| EXECUTION_REQUEST_R1.json | 6,801 | 200c4a1d90885d9b68ca1347c10cdc0944a7caff0ff5ef3c0679caa547c72930 |

原件根目录：/tmp/chain446d-m02-single-head-plan-v1/。本包 REVIEWED_SOURCE/ 保存上述四份精确文本，STATIC_IDENTITIES.json 保存独立身份核对。

## 逐项核对

### 1. 输入、来源和零头基线

worker 163–253 行限定原有 64 个 train rows，核对 manifest、每行有效长度、来源行与 PCM 身份、H 元数据、科学源码 freeze 和全部 22 个原参数身份。四来源分区固定为每来源 16 行，并与既有分区记录一致。

零基线明确来自历史 selected silence，而非原始非零 speech.pt。两个零头参数的 shape、F64 CPU dtype 及全零原字节摘要均有条件核对。原始 loading checkpoint 通过已冻结 H META/来源契约绑定，代码诚实标记没有重新验证它的原始完整 checkpoint 文件。历史 selected checkpoint 仅从允许的唯一 ZIP member 读出并核身份，不反序列化或运行。

唯一另一个允许打开的 archive member 是 HIDDEN.train.npy。源码没有 val/test/image member 的数值读取路径，也没有目标可见的推理路由或按样本选择 OOF 折的部署规则。

### 2. 原共同输出的逐字重构

worker 285–314 行使用原四个 OOF 的固定系数，从 +0.0 开始，按 ray 0 到 3 分别乘法、左折叠加法，最后乘 alpha=1。只按真实 valid prefix 访问有效坐标，重构 219,723 个 little-endian F64 word，并要求摘要为：

c6084c46fb491f002d4502fdbf21c7cc8ddc3b032f83e693161787411e64e906

未增加负号、atanh、归一化或重新搜索混合权重。mask 外用 NaN 标记，不作为求解约束。

### 3. 仅一次候选构造

worker 317–380 行构造 [H,1] 的 64×65 设计矩阵，按每个输出列的实际有效行集合分组。由嵌套 prefix mask，最多 64 个非空集合；组及列按首次出现的最小输出列排序，行保留原次序。

每个非空组只调用一次 scipy.linalg.lstsq，固定 gelsd、cond=65×2^-23、check_finite=True、不覆盖输入。空组系数为零。没有备用阈值、ridge、solver、步长、dtype 或重试。所有问题列数 65、有效行数至多 64，因此返回 residues 为空；代码明确另算残差，保存奇异值、数值有效秩和逐列残差，未将空 residues 当零误差证明。

C64 保存为诊断和 F32 构造来源；实际 head_constructed 只在唯一 F32 W/b 完成序列化和回读后成立。

### 4. 头接口、dtype 与实际前向

worker 383–434 行以 W[j,k]=C[k,j]、b[j]=C[64,j] 生成两个 little-endian F32 数组，完整保存和回读，并检查 dtype、shape、连续布局及字节相等。回读数据再提升为 Python float；C64 不另行评估成第二个候选。

worker 437–567 行将冻结 H、回读 W/b 转为 Python float，逐坐标执行 64 次分离乘法与左折叠加法，然后加 bias、调用 math.tanh。没有再次对 H 做 2H−1。BLAS 只用于求解和残差诊断，不用于这条声称的标量前向。该结果应解释为固定 H 上的 F32 存储、F64 标量重放，不是全模型 F32、PyTorch 或 HIA 前向。

### 5. A/B 的数值和数学口径

worker 489–567 行把每个实际 p 的 binary64 word 精确映射为 u×2^-1074，与 PCM 整数 t×2^-15 配对。因此 C、A、Q 分母分别包含 2^30、2^1089、2^2148；每行除以真实有效长度。新 C 必须等于既有 C，同时检查 A²≤CQ。

质量仍是 **−1/4−MSE/2**，包含固定 −1/4 偏移。零头实际 quality word 和其精确误差须逐行等于历史回执；新头质量也按同一标量求值顺序形成。所有旧/新、理想/实际端点检查 [-4,0]。

worker 570–638 行：

- A 从旧 **ideal B** 出发，扣旧基线误差和新实际质量相对旧 ideal_quality 的差，避免从已扣误差的旧 net gain 再重复扣除。
- B 对同一实际新输出重建精确矩，固定 alpha=1，保留全部 16 个 theta/mu 角点，并扣自己的旧、新两端误差。
- 每来源 16 行、语音 mass=1/2，因此矩及误差的 source contribution 使用 1/32。统一界取所有来源的适当最坏值，未漏另一端或再次乘、除语音 mass。
- B 的形式路径是实际输出 P 的抽象输出空间射线 sP；它只用来比较零端点与同一 P 端点。**没有主张 tanh(sz)=s tanh(z)，也没有认证完整 head 参数缩放路径。**

两种验收都执行，不根据 A 的结果改候选。protocol_completed/passed 表示协议计算结束，A/B 正性由独立字段表示。B 单独正性不代表 OOF 函数或逐字 teacher 输出复现。

### 6. 资源与失败证据

launcher 75–181 行以 create-only launcher01、execution01 和一次 Popen 阻止自动复跑；worker 685–786 行实施 512 MiB 地址空间、CPU hard 40 秒、每文件 16 MiB、单 CPU、数值线程 1、body alarm 60 秒。外层独立轮询，deadline 80 秒；保存原始 stdout/stderr、exit、timeout 和 worker RESULT 身份，缺失 worker RESULT 不可能判成功。

各阶段有 STARTED、PHASES、mask 系数分块及已完成输出。普通异常保留错误和已完成计数；硬杀可能没有 worker RESULT，由外层原始回执区分。未见 worker 内 subprocess、网络、H/Cloud 或模型运行调用；数值线程仍属于同一个 worker 进程。

需要准确保留以下执行边界：

1. 80 秒是外层停止子进程的轮询 deadline；轮询、最多 5 秒回收等待和结果写回带来额外开销，不能写成整个 launcher 返回时刻的数学硬上限。
2. 文件系统故障、硬杀或最终序列化失败仍可能让 worker RESULT 缺失。这是失败状态，不能补造成功或重试。
3. 12 个 runtime pins 确认的是列出的文件，不是进程中所有 Python 模块、动态库和同 UID 并发状态的闭包证明。
4. 512 MiB/时间上限内能否完成、A/B 是否为正，必须等待唯一实际执行；静态复核不预言结果，也不授权提高上限。

## 资格保持

候选仍仅针对既有 64 行开发样本。旧 full-fit validation 失败记录保留；没有 fresh holdout、新来源、完整 checkpoint 安装、原 PyTorch/HIA 前向、全网 F32、生产采用或真实费用资格。本审阅没有触及 M01、M05 actor、Chain 写入或 Cloud。

## 审阅活动记录

仅标准库文本读取、SHA256、AST 和冻结清单字段比对。没有 import worker/launcher/数值库，没有读取 H/OOF 数值或新的 validation/test 输出，没有求秩、拟合、运行模型或派发 H。所有实际执行权留在根代理的单一派发中。
