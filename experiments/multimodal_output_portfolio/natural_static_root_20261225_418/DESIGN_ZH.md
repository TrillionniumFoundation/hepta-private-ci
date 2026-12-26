# 自然媒体 16 个静态根组合：独立执行合同

固定原 memory_anchor 完整22块、原 saved embedding、fixed-H 初态/carry、head/codec，对原8+8个 development context 实际执行16个四位计划。无梯度更新、无新holdout，不改原八候选 gate，不声称一般非熵递归 NDU 已接入。

## 真实执行

四位依次为文字、图像、音频、视频；1调用该完整head并以原compose修补，0复制观察原件。每计划每context独立执行，禁止复用其他计划的 state/head/生成payload。输入 availability mask 不变。0000零begin/carry/head/actor；其余一次begin、仅被选head、零actor/continuation、innovation=0。

付setup后，每请求重新admit四份观察。有生成位时先付完整INITIAL reservation再begin。原engine实例step被透明observer包围：只转发原参数、调用原函数、记录其原始initial/final字节与work，退出恢复实例原布局。完整F32 head words、四个实际payload、ledger、完整F64物理字节全部保留。原core/upstream文件不修改。

每阶段128次交付及失败回执先封存GENERATION_FILE_MANIFEST/GENERATION_SEAL，再读reward targets与旧评分基线。评分用原四模态quality、sum(q)/8+min(q)/2、费用在指数内、eta4全局pooled CE。失败保留已付费用，不对成功子集重新归一化。train只选择一次；eval绑定完整train manifest与selection SHA，核对已封存选择后才读eval观察，eval全16报告但不重选。

## 费用与选择

setup=1/1024、STOP=1/256；生成任一模态再收完整INITIAL=1/8；生成位copy按visible sample count，复制位按raw byte count，单位价格1/2^24。0000精确等于旧copy-only，1111精确等于旧memory root STOP。旧INITIAL不拆分，未算head不给虚构marginal折扣。每项尝试前收费，失败不退款，未开始操作不收费。抽象费不等于硬件成本；共享source/model/bank准入、保存产物和评分实际耗时另报。

成功阶段计划：128请求、512payload、120begin/initial-carry、480初始宏步、每模态64个head、256总head、0actor/continuation。它们是冻结前计划，须由真实调用回执验证。

全部16项显式保留。合格要求八个交付完成、四输出全有效、文字全非空。取合格候选全局最大训练CE为Cmax，CE>=Cmax-1e-8者进入平局带，再按精确平均fee最小、固定四位字典序选择。全局带避免逐个incumbent比较造成epsilon非传递。此数值容差不是统计置信或向外舍入保证。不使用原八候选“全部模态均值不下降”门，仍完整报告全部模态均值。

## 旧端点对齐

新生成封存后才读旧manifest/TREE/SCORE/PANEL元数据，不读取旧payload。0000实际payload SHA/质量/fee对齐旧copy；1111实际head SHA、payload SHA、根physical state、质量/fee/reward对齐旧root STOP。旧全树计算不计成新static执行。

## 源、环境和资源

原core27项与upstream12项均原字节vendored，保留旧manifest。新manifest绑定完整闭包。环境精确为Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0；原bootstrap再核包版本和物理签名。

独立身份ndu418-natural-static-root-local-first-v1，独立runner local-natural-static-cpu600-as16g-v1。新runner自有contract/train/eval三角色，不改旧runner角色表。单子进程/单CPU affinity、nice>=15、CPU550/560秒、wall600秒、AS16GiB、单文件4MiB、no core；Store合作期限570秒、raw32MiB、3000文件。新输出目录拒绝覆盖，不自动科学重试。contract只做纯Python费用/选择边界验证，无模型导入和私人输入。

源冻结和独审前不执行contract/train/eval。首次成功或失败都完整保留。父代理的独立成本敏感度附录不改变这里主价格系数1、16候选、选择门槛和冻结模型。

## 首次执行前的记账修订

独立审查发现：原始未执行版本只从成功交付的 trace 汇总物理工作，可能漏记 carry 完成后 head、compose 或写盘失败的请求。新版本把原 carry 返回的 work 与 steps 在任何 trace 写盘前记入请求 ledger，再统一汇总全部成功和失败请求。carry 自身中途失败时，保留已付 reservation，并明确标记 partial_physical_work_unknown；不会把无法观测的部分工作记成零。公开合同使用轻量 stand-in 注入首次/第二次 trace 写盘失败、后续 head 失败和 carry 失败，不导入或执行科学模型。旧未执行的完整源码和清单另行保留。
