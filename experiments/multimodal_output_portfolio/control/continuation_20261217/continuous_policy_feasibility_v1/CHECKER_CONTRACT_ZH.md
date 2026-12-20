# 冻结矩阵与证据检查器

1. 过去的 audit_saved_baseline.py 已一次正常 exit0，39,681 项纯保存数据核通过；三件输出未改、未重跑。PAST_SAVED_AUDIT_EXECUTION.json 转录当时请求及 chunk 8f98ef 的结构化结果，不声称另存了原始传输字节。最初将整数 leaf_scores 当集合的只读 AttributeError 保留。

2. 本次 prepare_matrix_and_verify.py 为 29,096 B，SHA256 fe28abe86cea9328e22cdece1e2d8d3b4905b516df55d1172471050f8cf82e1a；作者未运行、import、AST 或 compile。它只构造保存树矩阵并检查给定有理数证据，不执行 LP/DP/rank/model/exp/log。默认 INPUT 的 certificate=null，ROOT 唯一 launcher。

3. 原 ZIP、audit、feature 文件按 INPUT 的 bytes/SHA 读取。ZIP 16 件、展开 2,903,455 B，仅内存读取，逐 member SHA；不执行归档 model/tree。当前677d与floor95899分别绑定。输入前后哈希相同；输出目录 create-only。代码不改 ref、原实验或 HIA 准备。

4. 旧112E/392F全保，增加120同reach feature alias和1440 ratio21行：360个非负occupancy、232E、1832F；24个中心化归一品质行A、1个自由τ。text exact support不加正余量。两个层分别d=0、d=δ64/s；δ64为原binary64阈值的精确分数。实际浮点残差误差η仍null，不声称精确层与浮点门逐位相同。

5. 可选certificate绑定整个canonical MATRICES.json SHA。primal含360个occupancy与自由tau，验证全部E/F/24A。dual含232个自由y、1832个非负z、24个非负lambda且和1，验证360列Eᵀy−Fᵀz−Aᵀlambda≥0；上界b·y−f·z−d·lambda。负primal不证明不可行，非负upper不证明可行；有效upper<0才排外包，primal=dual才闭合外包最优。不得由此授予共享115可行性。

6. 可选span证据固定39/1组与18坐标；只检查外部系数是否精确重建特殊feature，不生成系数或算rank。成立时仅排除该baseline连续目标表的共享表示，不排除另一张满足32κ的表。所有分数须规范十进制字符串对，正分母且约分。

7. 输入整数512bit、约分4096bit、临时整数8192bit、受控分数操作250000次；计数不包括构造、比较和JSON。CPU工作20s/RLIMIT20–21s，wall25s/alarm28s，AS256MiB，NOFILE64，单文件2MiB、总4MiB；没有外部watchdog/cgroup/磁盘quota。越界UNKNOWN，不证明没有更大合法证据。

8. 允许六个输出：MATRICES、BASELINE_WITNESS、FEATURE_CONDITIONS、CERTIFICATE_REVIEW、RECEIPT、MANIFEST；后两件各128KiB且计总量。部分写或readback未闭合时保留unsealed prefix，不继续出版；现存目录无所有权，不能往其中写失败receipt。成功必须正常exit0、stdout publication_complete=true、完整六件与manifest。早出的单件不能替代全终态。

9. 默认无certificate只得矩阵与已知见证，optimum、共享可行性、rank与浮点门等价均未知。真正求最大slack、精确span消元或新的NN/控制器算法须另目录、另冻结输入与预算；不得借本PROCESS调用。作者只作全文静态核查与字节身份核，负例清单尚未执行。
