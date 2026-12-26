# 保存数据上的 English384 critic 稳定拟合后继

## 目标与已有事实

本入口只重拟合原 f=0 参考实验的 critic。原实验 H1a2b44c649a-d253-34b2d 完成了一次构造、640 次 forward 和三种固定拟合；技术 H0 不代表质量通过。原 learned/P0 在 calibration 的全部根状态都裁到四个 +4 并 tie-abstain，旧权重、200 步记录、teacher、calibration/test 和负结论全部保留。

旧步长 1/8 在原控制坐标和偏置构成的一个子空间已经过大。精确 Q24 Rayleigh 下界大于16，所以 eta×lambda_max 大于2。这个结论不借 calibration 调参，也不要求猜测 NumPy 的误差方向。约束投影可能把发散变成边界振荡，不能据此声称一定趋于无穷。原 L1 径向缩放不是欧氏 L1 球投影；两项都是拟合方法问题，不能通过改 tie 或放宽 clip 解决。

## 固定拟合数学

训练目标、每列 legal mask、各列分母、ridge、384+384+32 输入、偏置、约束内缩65535/65536、Q24 量化、效用乘64、clip 与 selector 全部不变。只替换 critic 的 fit_kernel；task/P 的旧函数和原 reference 默认入口仍保留。

对每列 j，以 z=(x,1)、n_j 为该列合法样本数，使用精确上界
Lbar_j = 2 sum_legal ||z||²/n_j + 2/1024。
偏置进入 z 能量，但不收 ridge。步长为不超过1/Lbar_j的最大二进制幂，完全从 fit 输入决定。固定200步，无回退、重试、早停或按 calibration 选参。

L1 用精确有理排序阈值和 KKT 条件得到真正欧氏投影；之后的 F64 向内舍入有显式误差。L2 使用整数平方根包围欧氏径向目标，再向内舍入并检验实际 F64 范数；没有把一般无理投影冒称可由 F64 精确表示。偏置投到原 box。

NumPy 只提出候选。每列实际 F64 系数、偏置、target 与原 Q24 输入共同定义的 MSE+ridge 用整数/有理数精确计算；四列都不增才整体 commit。失败保留 last_candidate、last_accepted 和工作前缀。固定200步的实际程序不继承理想无扰动 PGD 的收敛率。

## 保存输入与来源

SAVED_INPUTS 固定268个原成员，共3372731B：11个原 JSON、fit.owner_inputs.jsonl 和256个原 packet。每个成员都与旧完整 OUTPUT_MANIFEST 对上，并在本次调用前后完整读取、核 SHA 和原9字段 metadata。metadata 使用十进制字符串，保留 inode、mtime_ns、ctime_ns 的精确整数，未经 JavaScript Number 重序列化。

旧 OUTPUT_MANIFEST 与 RESULT 另作首末全字节哈希。旧 RESULT 不解析，其 calibration/test 内容不进入科学计算。旧 manifest 的成员名字/hash以及旧 TRAIN_CRITIC/TRAINED_BUNDLE 的既有证据不构成重新运行。原64 fit行、320 Ready行、896合法 teacher 值与真 P 状态直接读取；不重新渲染、不重新生成标签、不重建 teacher。

原 artifact 回执是 {name,bytes,sha256}，输入清单是 {bytes,sha256}。FIX01 按实际原件匹配这两种形式。Root 已从完整 archive 提取的 TRAINED_BUNDLE、FIT_ACQUISITION 与这条接线静态吻合。新 critic 的 training_source_sha256 和 numeric_epoch_sha256 必须分别指向新 freeze 和本次新 before epoch；原 task/P header不改。

## 执行顺序

1. Root 正常发布并批准四个 AUTH 槽，create-only 材料化新 source/transport，run_v1 保持不存在。
2. 新入口完整核 source/AUTH、原 observer 来源、原 H0/双EOF、完整旧 manifest、全部268 pins，以及旧 MF/RESULT 实体；检查 free floor加剩余写帽后才新建输出。
3. 继承 MiniLmEpoch 预检完整182项数值库目录及本次24源。只替换两个旧资格 source-policy roots 为新的 source_v1，库版本、文件、别名、CPU能力不变。
4. 导入原 NumPy/ORT/tokenizers 和本次已核源码，记录本次完整 before epoch。ORT仅导入和读取 provider inventory，不构造 Session/Tokenizer/encoder。
5. 运行12个固定算子例、60项命名检查。所有通过后保存独立 OPERATOR_CHECKS。这里含3个一项 exact objective 调用，不计作 fit。
6. 只调用一次 critic pipeline，固定200个候选更新、800个真实 dyadic objective gate，然后原8个 typed HEAD及其 MASTER/EXPORT。读取旧teacher与P，0encoder/task/P fit/calibration/test。
7. 保存量化证书与 teacher F64 转换误差，首末重新读取268个原输入；独立 after epoch、CPU、旧证据、source、AUTH全部闭合。
8. 全量输出 readback 后写 RESULT/MF，检查晚期close、time和free；最终 stdout与原H终态共同裁定。

正常有34个输出文件。预算中的400 matmul、800 exact objective/143360000 dot terms是 critic 阶段计数；加上固定算子例，本H共有803个 exact objective/143360003个对应dot terms。无任何模型 forward。科学 H600/work540/final580、3GiB/CPU200、256MiB写帽保持。

## 数值 epoch 与真实成本

旧实际 EPOCH_OBSERVATIONS 包含 OpenBLAS、libgfortran、libquadmath、NumPy multiarray 与 linalg 库，均与182文件绑定一致。这只证明旧时窗来源；本次必须重新观测首末文件、模块、mappings、别名和metadata。延迟加载引入未准入文件/模块时拒绝，不扩目录放行。

NumPy import/provider inventory、投影排序/isqrt、精确大整数点积、证书、导出、哈希和输出都是真实工作。逻辑计数不是机器指令、能耗或计费证明。应用I/O表不覆盖库导入内部全部系统调用，继承epoch另计。free的1秒是检查节流阈值，不保证连续每秒采样；所有实际间隔保留。

tmpfs容量没有预留。页和进程共同受真实H内存与共享主机约束。初始化仍需2GiB+256MiB可用，收尾仍需2GiB；失败不修改guard或重放。

## 量化、selector与结论边界

原Q24系数量化加两侧head dot和control dot舍入，对同一系数函数给出效用误差上界25728/Q24。原有理teacher到F64(q/64)的误差单列并乘回效用单位。selector若在tie时abstain，必须记录 alpha=max_legal Qhat-Qhat(selected)；不能把tie-abstain等同argmax。局部regret界为2×(teacher误差+量化误差)+alpha，且只适用于同一合法菜单及已经证明的误差域。

本轮不计算 calibration/test 策略输出，不声称质量改善、自然分布泛化、生产采用、Rust/Cell资格或一般递归NDU闭合。原 f=0 P0 轨迹把P置0；它只在本期望特例及其他控制/费用P不变的条件下作旧比较。非零递归后继必须在同一真实P及原递归算子下另接，不能把其已除64的 target_rows 再次除64。

## 失败与接受

first_error永久保留。critic_fit_returns 统计含导出的父pipeline返回，实际数学更新看 science.fits.critic.completed_updates/complete；不得把导出失败误报成没有做fit。任何晚期 output/close/MF/epoch错误都令最终H失败，即使先写RESULT曾标passed。Root必须核H0、完整durable/terminal双EOF、最终summary、完整MF和所有原始输出；一个summary或一个RESULT均不够。所有actual槽仍为空，当前包只经过源码/字节/数学核查。
