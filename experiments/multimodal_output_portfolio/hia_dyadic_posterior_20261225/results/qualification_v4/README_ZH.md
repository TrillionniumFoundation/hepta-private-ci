# HIA 整数有理 Bayes 原语：v4 首次实际资格

冻结源码 53ff686b7077bcffc27117cebc9b6c1ba5902630 与绑定适配器 b01fc9d8127f53fe8bc40e14367e3d1f80b1f442 已完成一次正常 MCP 资格。原 345 输入的 1,380 条实际返回均由已发布的只读核验器逐条验证：690 次 native、690 次 VM；两份 native 运行使用同一 ELF，各 345 次，warmup=0、repeat=1。核验器和本归档程序不新运行模型、ELF、VM或求解器。

二元对称似然合同是 P(Y=1)=p/16，K(+|1)=l/16、K(+|0)=1-l/16；HIA 返回整数 n=pl 和 d=pl+(16-p)(16-l) 的打包值。主机再精确解码事件质量 d/256 和后验 n/d。287 个定义案例、2 个零事件案例、56 个越界拒绝分别保留；合法 0 与 1 后验没有被删除。它不是一般似然、浮点后验或大模型训练资格。

实际准入 Core 为 1 函数、2 个 u8 入参、u32 返回、3 blocks、56 ops；Core admission、同 Core 等价、encoding 与独立安全标量 lowering 均 proved。Encoding 是同实现完整重导出字节检查，独立 lowering 为 safe-core scalar supplied-ELF x86_64 scope，5 项 SMT 结果为 SAT/UNSAT/UNSAT/UNSAT/UNSAT；完整原假设与查询保留。

评价的 unchanged、adopted=false 与正确性通过相容：目标是 artifact_bytes，同一 ELF 13720 B 对比自己，没有优化或部署。没有据两次计时宣布加速，更未把该整数片等同于全 HIA F32/F64、400 状态或多模态模型。

成本必须按层区分：context sampled 到 evaluate 提交的 UTC 差是 660.760903 s，到完成观察为 692.038903 s；这些包含编排、读证据、存储和网络，不是内核计算。服务报告评价至报告 7.100605985 s；两 native 子进程共 0.258027360 s，VM 子进程共 5.887260264 s；独立 lowering 1.6716904520289972 s。细分见 COST_AND_CONTROL_TIME.json，时钟口径不能简单相加。累计未归属的 discovery/read 日志不能全部记为本轮；external/full search costs 仍不完整。

v1/v2/v3 的真实失败均保留。特别是 v3 600 s context 到期不记作成功，未报告的评价调用数与成本继续为 null。v4 仅提升控制预算上限至 1200 s，没有人为等待、扩矩阵、扩 native 30 s 或重试评价。后续只读工件装配先发生一次输出目录已存在错误，之后只换新文件目录，原失败保留，没有重跑科学。

本组公开 JSON 去除了私有宿主别名、home 路径与完整控制器参数。完整原返回、22 次 submit/observe、66 个文件进程、实际声明/证明/ELF/29工件、345 行逐项核对和原 stdout/stderr 保留在私有母档，公开原始返回指标没有修改。Library 上传仍待可用的官方桥；此处不声称已经存入 Library。
