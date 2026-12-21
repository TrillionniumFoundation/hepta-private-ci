# Selected-path 执行前资格细则（源码候选）

当前仅写源和 AST；无 import、模型构造、数组读取、资格或训练。正式 freeze 须包含 experiment_io.SOURCES 的全部文件、七个既有 train/初始checkpoint身份及旧 model.py 的精确身份。尚缺的后继源正常，不能因此跳过完整冻结。固定初始化来自旧训练 freeze 的原字节，不读取旧 validation/test/external。

## 实例与路径

每 seed 新建两个参数值相同、存储不相同的模型：selected 与旧完整树。两个实例的 live 图不相连。固定训练前两行 ID1059/205，3 seeds；每行完整强制320历史，共1920 forced π 路径。比较 token、图片、quality/value、概率、事件支持、公共特征、账本和严格排序。targets 只在路径返回后参与终端评分。

另在同样两行上真实生成每 seed 两份独立π副本和一份greedy控制路径，共12条随机π、6条greedy（token仍随机）。这些是资格路径，不是额外训练；原5400更新/691200训练路径预算不变。重放仅用保存的概率、原始Generator状态与固定Torch multinomial，不重新运行生成器；明确不是独立实现RNG算法，也不把forced历史当作真实抽样。

## 数值与导数

canonical 分布为 exp(log_softmax)，与旧 softmax 只按既定浮点容差比较，不宣称逐位相同或字面F64 sampler解析恒等。另报告 p再归一化与softmax(logp)的残差、选中logp差；选中logp绝对容差预先固定2e−10。合法概率为零、非有限或路径概率下溢均为失败，不floor或删轨迹。

在全部18个参数张量上分别核：随机J的完整路径surrogate、条件均值baseline所给的LOO期望、event-bound目标，以及H的完整树/π事件score/greedy W混合导数。所有枚举外层概率均detach；F direct、logp状态链、W direct保留。greedy重加权使用detached token mass并只保留compatible历史，不能错用π mass替代。

直接路径、token score、actor score的梯度分别保存并核对其和；数学上不依赖某参数的分量显式记零/unused，不把零误记为非零激活。总J的全18梯度应实际连接。scalar Torch图另重现两条公开的baseline/LOO反例，并调用本次真实surrogate/双副本代码；该标量检查与真实网络的数据资格分开。

对全部18个张量固定方向，两步长1e−5/3e−6核随机J与局部固定greedy支持的event目标；每个差分采样点核confidence排序和greedy支持与锚点相同，不以此冒称整个参数区间的形式证明。任何扰动都在finally恢复，前后参数/固定buffer逐字节相同；优化器更新数严格0。容差为已发布DESIGN所列，不因结果而扩大。

初末训练完整诊断将使用新canonical law的complete_diagnostics，不拿旧softmax数值当作逐位新law。该模块须另与forced路径及旧树对照；仅诊断时全展开，正式更新仍selected-only。

## 失败和退出

首失败保存具体检查、实际/期望数组、完整trace、双方参数身份及可得的Work/RNG状态；停止后续seed，不补跑。每个实际比较写JSONL，原始tensor以NPZ保存，包含合法的mask −∞，不会把它伪装成非有限概率。

外层900秒是owned-process等待窗口；首次失败/超时完整保留。只有实际进程exit0、全部3seed/声明路径/导数范围完成、原件清单闭合、源/输入前后不变，才生成可供训练消费的权威退出收据。内部passed不能代替真实退出。训练另需该收据和其绑定清单，不能仅查看资格JSON里的布尔值。
