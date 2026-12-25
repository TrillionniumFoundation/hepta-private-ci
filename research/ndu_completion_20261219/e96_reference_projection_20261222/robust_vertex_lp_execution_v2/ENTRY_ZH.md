# 完整污染顶点 LP：薄入口与两次独立授权
## 1. 固定目标与实际输入
本包只消费已完成 MAC 顶点提取的原 gzip。三种子 7103/8207/9301、原 512 ID、epsilon=1/512、eta=5、96 列顺序均不变。
均匀 root 的 g、1536 个 H 行与 512 个 R 行来自同一已钉住的 2049 记录；不重新计算模型、AD、NPZ、锚点或目标。
实际 MAC H=1a2a8704931-d253-1d370、digest=12c8f7ca7f27617c4c60789f5e966fa25378a0fee6a4a9c1d6e7f6a1824892cb。
其 RESULT/MANIFEST、三个 SUMMARY、三个 gzip 与 INPUT_ORDER 都固定原字节；公共 H 投影为原 Git 字节的另一个只读来源。
来源准入检查原旧 64 导数/叶值/矩、原成本延拓与完整 projection 的已完成精确回读。此次不冒充重新读取或验证原 NPZ。
完整三 seed 原始压缩矩阵 60,452,088 B；十项数据首遍 61,462,714 B，正常首末总 122,925,428 B。
不增加原稀疏策略的 Bz=0 或任何均值等式。沿用实际 CHECK 所证的无穷范数盒，不引入 L1 限制。
## 2. 两阶段和严格分类
先运行 qualification，Root 实际读取 H0/完整持久终态与双 EOF 后，才能单独签发 actual；本包没有自动调度器或子进程。
qualification 为九种小有理几何各两个问题的 18 对提案/核验，另七个确定拒绝，共 25 预定结果。
七拒绝分别为负对偶、篡改目标值、bool epsilon、bool 行号、缺最后一行、专用 callback 故障、两个已 checked 的16385-bit生成因子经注册乘法产生32769-bit结果。
该负例从已保存失败JSON独立读回，核 attempted=1、returned=0、maximum_fraction_bits=32769、checked_values=3及complete=false；未提高任何上限。
全局截止不充当可接受的负例；每个预期拒绝后仍调用真实 checkpoint，保存该调用的首错和全部已登记费用。
实际三 seed 的主问题为 max g·z，H z≤0、Rz≥0、||z||∞≤1；主问题的弱 root 门只是闭集松弛。
P=0 且精确 primal=dual 时给零均匀 root 上界，不把零方向当成功。
P>0 且 min Rz>0 时才报告参考层严格 root 最优方向。
P>0 而 min Rz=0 时，固定调用辅助 max kappa，H z≤0、Rz≥kappa、||z||∞≤1、0≤kappa≤||R0||1。
辅助 kappa>0 及 g·z>0 给严格参考可行见证，明确不声称它使均匀 root 最大。
辅助 kappa=0 必须由同一个已核 exact dual 等式支持，才排除全部 root 行同时严格正。
所有输入缺失、位长/时间/运算上限、活动集合循环、部分扫描和任何 IO 失败均为 incomplete，不生成零最优或不可行结论。
后续 seed/mode 记 not_run，不重试，不调整 epsilon、rho、目标或约束。
## 3. 费用口径
冻结 core 复用原 Arithmetic.operation 和 Bland 原语；原 solve 不调用。
每 API 先持久登记完整 700,000,000 scalar 上限，覆盖输入准备、subproblem、完整扫描与终端；dictionary init/pivot 预约是从属记录，不重复计费。
每次完整 2048×96 内积扫描含 589,824 次注册运算，已包含在实际 Work 全局计数，不能用 pivot 预约之和替代。
每 API 原始矩阵整数上限 16384 bits；新返回 Fraction 上限 32768 bits，500000 个解析记录，20000 个全局 pivot、128 轮、最多 256 活跃行。
32768 只是明确的失败上限，没有证明实际 96 维消元一定能在此内完成。上限耗尽保持未决。
原 checked_values、canonical 解析、abs、注册 scalar、最大被检查位长分列；包含被拒绝值，不能把 32769 边界例称为成功返回。
固定 fixture 构造、整数/GCD、比较、JSON、SHA、压缩、NumPy 导入和所有墙钟/CPU 均不冒充上述 scalar 数。
qualification 最多 43 API：19 proposal（含一个故障）、23 checker（含五个拒绝）、1 bounded value。
actual 最多 6 proposal+6 checker；每个 conditional kappa 都是公开预声明调用。
报告 dictionary 预约、初始化完成、求解完成、pivot 完成及 scan 分开，不把含多个 subproblem 的一次 proposal 简称一次无成本 LP。
## 4. 保存后独立核验
Calls.save 先写、flush、fsync、close，再由固定 Book 全文读取同 SHA 的 JSON；独立 verifier 消费这一恢复对象。
checker 重新解码同一原 gzip、重新解析全部 2049 记录，并核全 2048 个有理乘积、无穷盒、非负对偶和严格 primal=dual。
checker 不调用 proposal/dictionary，不重演 producer 的运算日志；自身费用单列。
所有 1536 hard products、512 root products、96 dual residual 保存到完整 CHECK_PRODUCTS.jsonl.gz；每份 CHECK header 固定其 2144 记录区间，保留精确 root/upper/minimum。
该同运行 stream 在最终 close/fsync 后由全文件 MANIFEST 绑定完整 SHA；部分 gzip 或仅 header 不能作为完整交付。资格 18 份、实际最多 6 份完整 checker，记录不截取。
新增该单一 proof stream raw≤256 MiB，其余 event 流仍32 MiB；完整实际最多6×2144记录、每记录≤16690 B的32768位上界小于256 MiB。
每调用的 observation/首次异常、费用与部分进度在实际输出中保存；异常保存也受原有限 IO/时间边界限制，不能保证被强杀进程完成写盘。
每个 reservation 在调用或 pivot 前 gzip flush 加 fsync；一般 event 在收尾统一 fsync，不把两者混称。
原 first-feasible 端点选择、五真实门、旧参数与旧输出均未改变；此次只产生参考提案，未形成 F64 端点。
## 5. 显式 IO 差异
旧 ReadSet 的单文件 4 MiB 无法读取已固定约 20 MiB gzip；新独立 profile 为单文件 32 MiB、总 128 MiB、32 次。
正常 20 次首末读取；每次 os.read 先受实际剩余额度限制。文件 EOF 最多请求 1 B，实际返回计入总额度，失败不隐藏字节。
每次 proposal/check 使用同一首读不可变 bytes，但独立 gzip 解码，最多 12 流。
每流返回 raw≤128 MiB，单行≤1 MiB，另预留最多 1 B EOF 探针；全 12 流返回≤1,610,612,748 B。
解压内部工作、JSON 内部临时分配另受实际 H RAM/CPU/墙钟约束；该数是 API 返回量，不是假称 zlib 所有内部读取量。
原 close 主错保留和 finally 计时照旧；没有 gzip/文件失败重开或再读取。
Book 512 MiB/4000 次、184 MiB data+8 MiB metadata、64 MiB 文件、32 MiB raw event 流、16 MiB event 行沿原 writer。
新 LP 单 JSON 与其完整读回最多 8 MiB；超限失败。最终所有文件总 192 MiB、64 件，包括 RESULT 和 MANIFEST。
qualification 正常完整 54 件，actual 完整最多 22 件；失败实际库存可能是其部分并保存首次失败，绝不补造缺项。
正常输入数据两遍帽与 source/runtime/输出反读 Book 帽分开；bootstrap 两件正常 13132 B，失败额外≤2 B。
合并显式普通文件读取硬帽 671,101,774 B，不包括导入器和 zlib 内部工作；全部原件首末分别核字节。
## 6. 时间、来源与执行范围
qualification 申请 H300s/1GiB/CPU100，工作240s、收尾280s；actual 申请 H900s/4GiB/CPU100，工作840s、收尾880s。
actual 的 4GiB 是本包公开的新 LP profile，不冒充原 MAC 提取 1GiB 未变，也不保证一定完成。
外层 H 终态由 Root 实际收取；内部 RESULT、文件写完或 stdout 成功不替代 H0、complete/durable/terminal-confirmed 和两个 EOF。
最后库存、最终 JSON、stdout flush 后均继续核相同最终截止；截止失败真实非零，旧 RESULT 不能独立升级为成功。
原 Native、Torch/model、旧 tests、Git、网络、云和科学 dispatcher 均不调用。
核心 source commit=57b450c3dfd377ddb297fe86beb2c412e091e13f；本入口须另由 Root 完整审阅、发布和实际签名。
发布依据是真实 connector 的 observed_commit、normal-ref 全内容/blob 相等和 ref 成功，不伪造不存在的 Git 子进程退出。
## 7. 参考方向与实际输出的剩余距离
参考 H≤0 的零裕量不保证有限步长；即使 root 全严格，仍须实际 binary64 形成/舍入、paired bridge/曲率与全部原真实门。
未来物理步仍为 s=t z/16，t=2^-k、k=0..7；本包不执行这种形成，也不承诺任何一个 t 通过。
有限 512 输入污染顶点的结论不能扩为所有动态状态、真实 q+ 的导数、未暴露数据或全局递归 NDU。
旧 USPS 结果不参与本次方向选取或调参；本包没有读新 holdout。
