# 三根视图稀疏不等式提案 V1：冻结执行合同
1. 本版是独立新方法，旧 root-margin/A+B/原四臂结果及失败均保留。只变 model、worker 诊断与 parent 对应准入；codec、tree、严格 interval、input admission、phase 生命周期原字不变。没有本版实际科学结果。
2. 参数及顺序已先于新 eval 分层以 Git de176f0dc96cfa9efd558ab1dcaec83084b78124 冻结。实际分层报告只作为旧实验解释，不选择本版参数、训练样本、锚、候选或停止阈值。
3. 新 TASK 为 /home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-three-root-inequality-20261218-v1；run_01 必须全新。固定银行、真实 v3 恢复、P/E/root 接收的九来源角色以及 RUN 中所有外部身份原字保持。来源物化只建十个 TASK 文件并验证八个外部原件，第九个已有 runtime receipt 由 admission 读取。
4. 外层保持 600 秒、1 GiB、CPU100%、nice15；父子共用启动后 576 秒截止、原 cleanup，CPU 480/481 为每进程界而非总 CPU 保证。所有原继承限额和资源观察门不放宽；没有新自动阶段或重试。
5. 四臂×四轮、16 soft proposals、224 完整树、28 strict intervals、4 原放松 oracle、17 checkpoints、128代表媒体保持。所有 actor/codec 输入不含 target；监督目标仅在 train soft proposal 和 train margin 证书使用。eval 只在训练选择结束后报告。
6. 三 gated 臂仍需原实际 CE 严格改善及 B 的完整结构完成、四模态固定 μ 各严格增益>0；joint_ungated 仍是明确无条件 control。没有降低门槛、删零质量/失败叶、改变 μ 的八context×73路径集合，或用 margin 证书代替完整树 gate。
7. 模型固定八 train IDs、原115个目标字节和八EOS，共123个槽目标；固定根创新顺序 (0,-1,+1)，得24视图、369约束组、66027合法竞争者。输出解码仍支持原完整合法 UTF-8 语言；这里 ASCII 是已有训练目标的输入事实，并非解码词汇缩限。
8. 每次先做原全部16参数块的 soft step（STEP=1/8，原 clip 和 static 规则），再至多做一次本修正。旧梯度字段完整保留，scope 明确为 pre-repair candidate；不把 STEP 当最终总范数，也不把 R8 当 soft+repair 总范数。
9. 从 soft candidate 的八真实 initial h 构造三 private views，z=[private,1]，维数17，1≤||z||²≤17。只有前25个文本槽、每槽257行×17参数参与生成，其余39槽不变。没有24行满秩前提，也没有 lstsq。
10. 求解目标只生成候选：按槽0..24、packet顺序、创新(0,-1,+1)循环64扫。每组计算全部合法竞争者的F64分数，选择最大分数、最小token ID的竞争者。γ_gen=1/128，违约时对目标/该竞争行作等量反向更新。
11. 实数理想更新为 δz/(2||z||²)，其中δ=γ_gen−(w_t−w_r)·z>0；它是单个半空间的正交投影公式。代码F64近似、逐行盒投影以及每扫合并球投影只是有限候选生成，不证明全体不等式可行、收敛、QP全局最小范数或不可行。
12. 生成阶段盒为[-4,4]，合并球中心为 soft text 参数，固定 R_gen=8191/1024。这个保守工作半径不从未来结果选择；即使R8可行，本生成器仍可能失败。没有 backoff、额外候选或扫描eval。
13. 求解子窗为4 CPU秒、8 wall秒，包含该函数 setup/循环，计时起于求解函数；before/after真实probe另计整repair成本。每组及每扫调用原共享 check；子窗只会收紧而不重设外层时钟。
14. 子窗是检查点式协作界，native操作/检查点可能越过阈值；不声称硬4/8秒或全16提案必能完成。名义求解CPU和wall子窗总和64/128秒是 worker成本子集，不能另加到已记录worker CPU，也不是总运行上界。
15. 明确有限停止为 solver_cpu_budget、solver_wall_budget、nonfinite_generation；返回未改soft候选并保存已完成计数。普通Torch异常、合同检查异常或共享deadline异常仍传播到原失败出版路径，不概括为“任何错误都fallback”。
16. groups_visited/constraints_scanned只记录已完成的有限分数组；触发非有限的当前尝试不计为完成。每提案最多23616组、4225728比较，整次最多377856/67611648；ball、box、slot计数与固定顺序前缀由parent核。
17. 64扫完成后只作一次F32转换，所有槽暂存后统一trial。最终全64槽参数必须finite且在盒内；此后没有clamp。对25×257×17=109225词，将每个有限F32精确转成2^-149整数单位，合并平方差必须≤64·2^298；尾部必须逐词不变。
18. trial只替换head0的权重和bias，其他参数逐tensor相等；再做八次initial相等核验。最终24个真实F32 head都先核完整64×257finite，逐合法竞争者整数margin必须≥2^141，原target-free UTF-8 decoder实际输出必须与完整目标字节相等。两者全部通过才 applied=true。
19. before/after probe各24，实际head/emit/decode最多48/提案；整次384..768，连canonical17024为17408..17792。initial为128..256，private-feature构造384，lstsq为0；worker和parent均逐份核汇总，不混入原树计数。
20. 最终证书可保证每context当前73路径中至少57条保留正确根文本（43个初始文本保持路径及14个首text根±1后保持路径）。剩16条末次text反馈状态未覆盖；没有全树文本最优或全模态改善结论。即使文本μ=1，旧严格B也不因饱和而放宽。
21. 只保存private feature/head的SHA、实际根payload、最小margin整数、soft参数SHA与合并整数范数记录；没有soft完整checkpoint、全private向量或全logits原字。外部不能仅凭这些hash独立重算完整margin或repair半径，parent核的是固定源报告和内部证书的一致性。
22. worker保存solver_stop、每槽访问/更新/最大deficit的F64词、sweeps/groups/scans、box/ball计数、solver和repair时间词。局部有限失败与未捕获异常区别保留；强杀可能无完整final receipt，原前缀保全规则不变。
23. 输出仍485 child+3 phase/log+2 parent=490，96MiB包含父记录和外部reserve；全per-file cap原字保持。cap和parent reserve静态和100628620，距100663296仅34676；无额外文件，不把该余量当RSS/时间实证。
24. proposal单件仍32768；独立纯JSON互斥字段并集上界27627，余5141。含48行最大payload/min-margin长度、25slot、24view、八root、16旧gradient block、两checkpoint SHA；形状不是实际测量或可发生的单一科学结果。
25. 最大生成tensor25×257×17×8=873800B，work与center合1747600B；实际还有clone/difference/native库和树等活跃内存。张量形状不证明峰RSS≤1GiB，正常父门cgroup与原H终态才是实际限额依据。
26. 新source/plan/input以SOURCE_CLOSURE和精确PROCESS固定；materializer母source独立新路径，正常create-only，不在科学TASK旁留下CAS文件。其18payload共用旧50/60秒、128MiB、512KiB原始字节/1MiB stdin界。
27. 准入依据完整二进制/文本原字、必要正常终态和实际记录；源码SHA不是未来immutable lease。新actual字段保持null，准备包及静审不等于新科学成功。
28. 当前精确源为model51e8c4b80df465cacc44ff2edecbdcd6e32762f7、worker c6eb7f94f5284e50afbe6b667897b784248da82c、parent59c5d8c12381cae74bdb23868ac022ea3174d96b；其余源见闭包，不改原模型参数数目827123。
29. Colab仅作另项静态兼容评估：冻结银行避免1.49GB权重单文件问题，但当前Python/Torch身份、desktop来源路径与1GiB正常监督等未等同。此精确包只提供原desktop正常请求；没有云计划/执行/资源放宽。
30. 全部候选仅Git/源码准备和纯字节/JSON核对：0候选执行、0AST、0模型forward、0H、0ref mutation。实际由ROOT独立审核后唯一正常派发。
