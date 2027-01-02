# 因果 Bayes veto + 两条局部轨迹记忆

当前为**已冻结候选，完整科学资格待执行**。本地只完成8条已暴露历史的独立后验核对、100个距离区间、216个预算组合、两个原型命中和精确数学前提检查；未调用新候选的HCSN producer，未评价新pairs512..543。这些检查不是完整资格通过。

## 方法和实际接口

本目录直接消费原F64-state HCSN producer及原77维二词FP32 P3。每个真实观测更新六个精确整数Bayes权重和两个原型的在线距离。原owner持有cursor和physical_time；该合同仅支持64个单位elapsed二元信号观测以及第65步显式全零终点查询，其他clock/profile被拒绝。

所有非终点输出原样保留。终点在两条固定旧轨迹的认证局部球中使用存储响应；域外仅允许P3与精确Bayes方向一致的改号。仍使用tau=ceil32(.020001)、R=1/8和精确abs(m)<=R−tau门。只改PRED/CTRL/ACT的六个槽，不改原core、时钟、其余22槽。

两条原型是旧冻结集的0和490，来自原P3已成功修复但Bayes反对的两例。它们是**两条有监督样本记忆**，不是运行时标签oracle。消费者只接收实际观测向量、owner状态、固定模型参数；不接收family、truth、seed、pair、episode、rowid或input hash。实际向量payload32770字节，压缩NPZ30993字节；当前Python对象与原模型/二词算术还有额外开销。

## 证明与不能继承的结论

[THEORY_ZH.md](THEORY_ZH.md) 明确保留硬target0与逐历史Bayes单调的冲突。新保证允许局部条件风险恶化：在指定独立实值Uniform生成模型及正确binary64舍入下，坏域质量小于2^-5950；域外条件风险不增。一个原信号历史给出严格正、但仅约4.36e-18量级的总体期望收益见证。它不能解释成实用能力提升或有限PRNG的概率保证。

原多项式的事件保持失败、上一版在暴露192上150→148的失败均保留。上一192已经是开发数据。新的192来自预固定pairs512..543（三族×32pair×两镜像），96个镜像种子对；只称相对已审原训练/评价与暴露集合隔离，不声称全仓从未用过。

## 运行和门

执行前必须把本目录全文件及依赖固定到Git对象，根级负责人优先安排HeptaRuntime Colab/Kaggle。运行命令：

```bash
python tools/hcsn/causal_belief_readout_20270101/run_bounded.py --output <全新原件目录> --artifacts <全新导出目录>
```

依赖同级原始quadratic_readout_fp32_20270101完整冻结胶囊，以及terminal_projected_readout_20270101的未修改driver.py、原暴露192 manifest。依赖Git blob在PROTOCOL.json与runner中固定。环境为Python3、NumPy2.3.5、SciPy1.17.0、小端x86_64和C11编译器。请求CPU、至少2GiB RAM及500MiB可写空间（不含包环境）；这是资源请求，不是实测成本。

云端科学进程CPU软480/硬500秒，线程1。所有NPZ先在内存生成，仍核原整体字节SHA；超过3.5MiB则按固定字节分片。全部原始文件再无损打成tar.gz流，导出20个≤3.5MiB的slot加INDEX/STATUS共22件，未使用slot显式为空。下载后按INDEX重组tar，再按NPZ_SHARD_INDEX重组原NPZ，不丢数组、不改门。两份只读输入tar包合计须小于8MiB且每件小于4MiB。

资格保持原639严格b、637保护、COLD/other767 RMSE≤.01及原producer字节复现。计划实际62465步、961次query；另外有1次769行native组件批次，所以总native调用应为962、总行数1730。Fraction/软件参考另计，不能把961说成全部工具或算术调用。

新面板逐例/逐族/96镜像对保存parent与candidate正确、修复、回退和事件RMSE；严格增益单列。零回退但零净增不称增益。全部失败、partial arrays、query整数权重/距离前缀和调用计数保留。

## 证据入口和限制

- PROTOCOL.json：冻结参数、生成律、概率范围、门和预期计数。
- INPUT_PRE_REGISTRATION.json：两原型来源、新inputs身份及零评价状态。
- LOCAL_UNIT_RESULT.json、INDEPENDENT_BELIEF_REFERENCE.json：已执行局部检查。
- THEOREM_CHECK.json：精确R余量、历史44联合概率和理论前提检查。
- IO_PREFLIGHT_RESULT.json：合成字节夹具的两片NPZ及归档完整重组已核；未调用模型。
- SOURCE_BINDING.json：当前文件与外部固定依赖的身份入口。

完整运行成本、独立新面板效果目前未知。parent/readout/辅助状态的计时片段不覆盖全部验证、选择、日志或IO，不能作为独立速度基准。该方法包含F64 producer、F64入口/距离/预算和Python整数，不是全模型FP32；也没有HIA、真实设备、闭环动作收益或foundation泛化资格。
