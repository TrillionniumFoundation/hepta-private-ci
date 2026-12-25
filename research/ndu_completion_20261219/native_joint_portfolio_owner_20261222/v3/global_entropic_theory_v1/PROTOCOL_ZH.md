# Native V3 全局 entropic 条件：固定审阅与代数核验范围

代码绑定 commit ca4bf923d0be4ce3679f4a067134b1d0a81513c3；分支名只作来源描述，不把后续可变HEAD当证据。
只读 Native V3 的 owner、joint host、joint entropic、joint action table、joint world model、work control 与现有fixture。
四个ROG文件均与该commit的GitHub blob逐字节一致；其余三个依赖直接从同一commit读取。
不改 Rust、不编译、不重跑测试、不读取模型/NPZ/USPS，不调用真实后端。

推导范围：固定eta、逐步加性净奖励、有限无环Ready决策图、付费Emit边界、同一合法菜单内可拼接政策。
不将一般recursive NDU、共享参数训练、经验联合律的总体准确性或deadline完成性当已证条件。
预先固定以下九项有限代数检查，不因结果另加候选或改常量：
1. MP1三层注册budget/refinement/paid-Emit算术。
2. 三状态确定性DAG中零续值贪心与精确后向归纳的差异。
3. 现有fixture的两个R+冻结V恒为3/4、真实剩余值均1/4的有理数关系；cosh严格性单独给符号证明。
4. 相同边缘但不同联合配对的有限分区和差异，取u=exp(eta)=2仅作为代数实例。
5. 确定性零奖励backup保留常数差，说明1-Lipschitz常数不能缩成gamma<1。
6. H=3、每层epsilon=1/8的残差累积可达到3epsilon。
7. 三步TV耦合失配界1-product(1-delta)与union bound，delta=(1/100,1/50,1/25)。
8. Emit-first的1e-12阈值允许严格正但更小的表值差；只核此标量比较，不称Rust重放。
9. 非单调递归聚合U0=-U1下，子节点贪心不等于根全局最优。

一次Python标准库Fraction检查，最多九项、60秒、单CPU100%、128MiB；每项及总量留墙钟/CPU/maxRSS。
数值浮点只用于第8项的明确binary64比较和其字值记录；其余运算全为Fraction与整数。
原始代码只读字节核对，输出仅写新目录；所有失败保留，不重放UNKNOWN任务。
