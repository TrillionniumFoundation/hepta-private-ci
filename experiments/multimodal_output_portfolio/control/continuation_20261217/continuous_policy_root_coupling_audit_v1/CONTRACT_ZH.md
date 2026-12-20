# 根耦合 LP：独立保存数据验算器

状态为 PREPARED_NOT_EXECUTED。本文件及源不提供新 LP 解；ROOT 是唯一后续启动者。作者未执行、导入或 AST 解析本验算器，未启动优化器、模型、exp/log、原科学源或远端进程。

## 独立重建与精确结论

固定原 MATRICES SHA256 2e1cb8291c3f1f41fc80e581801d106eca3645c997f2d63ad281a408bdf01a79，以及 FEATURE_CONDITIONS SHA256 a8b54b61cb1f46234b41c2bd147f884aead4e43347a6b59d6fac46b077464fb6。原矩阵的 360 个变量、232 条 E、1832 条 F、24 条 A 与所有附带字段均保留；对新矩阵进行完整 canonical JSON 字节重建比较。

验算器独立将根节点的 22 个 binary32 原词解释成有理数，核 remaining/mask 六词一致，从 h16 构造 28 对 L1 距离。每对、每动作、每符号新增一行，共 280 行，约束为 |u_cj-u_dj|≤(33/16)||h_c-h_d||_1。其根据是 box4 仿射头、1.5 tanh、softmax 单坐标的 l∞ Lipschitz 常数 1/2 及 q=(1+11p)/16；这是精确实数共享头的必要条件，不是未经证明的 Torch 浮点误差界。只有根 reach=1 使用这些线性行。

给定保存的 u、τ，独立核 u≥0、全部 Eu=b、Fu≥f、Au-d≥τ；重算 τ 为 24 个归一余量的最小值，同时逐项核保存 residuals。F 包含完整原 32 个 ordinary-quality κ，A 使用原 binary64 margin 对应的精确有理 d，不重设 κ 或 raw margin。

给定保存的 y、z、λ，独立核 z≥0、λ≥0、Σλ=1，并按列重算 w=Eᵀy−Fᵀz−Aᵀλ≥0。上界 B=bᵀy−fᵀz−dᵀλ，且逐项核

    B−τ = uᵀw + zᵀ(Fu−f) + λᵀ(Au−d−τ1) ≥ 0。

因此成功验算才产生该外 LP 的精确可行下界与对偶上界；只在 B=τ 时称此 LP 闭合。这里不存在跨根 1/8 因子，也不能取独立根最小值替代耦合目标。共享 115 参数的可实现性、实际浮点门与其误差上界继续为 null。

独立核保存的列修补：每根 ε_c=max(0,−min该根修补前45列)，根 flow 乘子加2ε_c、八 child flow 乘子各加ε_c，使该根 root STOP 列加2ε_c，其他44列加ε_c；上界增加2Σε_c。原 baseline 也重新核全部新 F，不能借旧可行标签替代新增行。

## 原件、执行与负结果边界

固定输入含八个完整 actual 原件、原三份矩阵/特征/baseline、实际 source/INPUT 与 ROOT_NORMAL。科学源码只作为 bytes/SHA 来源读取，绝不导入。NUMERICAL 保存原字并核 manifest，浮点提案不是可行性依据。

核八原件 manifest 的 size/SHA/Git 内容身份、normal terminal exit0 与 publication_complete、唯一实际调用计数以及 actual argv。源和请求与 ADMISSION 绑定；保存的输入后像声明和实际资源原记录一并保留。此 checker 的源不声称观察了过去进程的实时线程数或 cgroup。所有读取输入在末端再次完整 SHA 核验。

没有重新生成或重最小化 primal，也不重复39,681基线核验。算术只对给定矩阵与证书进行乘加、比较和约分；没有新 LP/DP、排名、exp/log、模型、采样或 Torch。这个程序是固定 actual 的独立 verifier，不是一般文件格式认证器。

## 有界执行与出版

单进程 CPython3.12.16 stdlib，-I -S -B -u。工作上限 CPU18秒/墙25秒；封存 CPU19秒/墙27秒；RLIMIT_CPU20/21秒、AS256MiB、FSIZE1MiB、NOFILE64，单 CPU affinity、nice≥15、28秒默认 SIGALRM。继承限额只收紧；无外部 watchdog 或 cgroup 承诺。

最多500,000次显式有理算术包装调用；不把它说成包含所有比较/构造的总指令数。输入导出向量和矩阵值核512位，合成有理数核4096位、临时乘加8192位；位长/内存/时间门只产生 UNKNOWN，不能伪称反例或不可行。单输入≤1MiB、声明总输入≤4MiB。

仅新建 REPORT.json、FINAL.json、MANIFEST.json，每件≤1MiB、合计≤2MiB；manifest 不含自身。每件完整写、fsync、原字读回，未封闭前缀不冒称完整。主失败原因在最终 publication 处理前独立保留并 stdout 输出；异常、资源不足、输入不一致或任何出版失败不覆盖成成功。ROOT 必须结合正常 exit0、完整三件与 FINAL passed=true 解释结果。当前实际输出与检查数量均未知。
