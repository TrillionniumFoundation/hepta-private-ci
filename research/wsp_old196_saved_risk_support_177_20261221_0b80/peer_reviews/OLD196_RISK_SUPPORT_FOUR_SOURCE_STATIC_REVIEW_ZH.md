# 旧七臂风险与正支撑审计：四文件静审

本次全文读取四份源码，未导入目标模块、未运行夹具、未读取任何真实动作／风险／own graph 载荷。完整输入身份见相邻 JSON。当前四文件未见数学或接口执行前阻断；结论不代替尚未完成的 pipeline／runner／协议审阅。

- `scalar_flags` 将保存的均值优势 A、最坏 hinge 优势 B 的充分门编码为 A≥0、B≤0，以及 A−20κB≥0。κ=0、1/4、1、4 对应的位索引和整数交叉乘号向正确；这只是固定原 η 下已保存标量的符号重核，不是重算 CVaR 或 PMF。
- `support` 只在固定行动或全部合法 continuation 的严格前向正质量支撑上做 BFS。遇 bad 节点停止展开，使 reached 为存在一条此前全安全路径可达的节点集合，first 为该类路径的第一坏点集合。共享节点只入队一次不会漏掉这样的路径，因为可达的非坏节点展开不依赖此前路径，且 fee/state 已在原图节点身份内。它既不是占用质量，也不代表所有抵达某 bad 状态的路径都以它为第一坏点。
- predecessor 给出一条确定性的实际安全前缀见证；sorted children 与 FIFO 固定选择，不宣称最大风险或最可能路径。零质量边丢弃，重复 child 合并，原每行概率和作为 Fraction 独立核等于1。费用字段不用于 BFS；原 exact fee-state 图及其 pin 是此解释的前提。
- unsupported 行只把原父动作作为恒等保护，其他合法动作仅有 legal 位，不据缺失标量推断不安全。`stats.legal/scalar_pairs/parent_anchors` 仅统计 supported 行，报告须与 unsupported_rows 并列，不能当作全部图动作计数。
- 三份177轴、父动作 SHA、原305派生动作身份、同一 reward manifest 与共同 η/1⁄20 尾质量链均有明确绑定。动态 allowed 集合只增加已在 pin 中的每案例10路径；原字长度／SHA、稳定 fd、gzip 单成员/膨胀帽和读日志帽保持。JSON 内其他 own 字段仍被物理解码，源码已诚实披露没有把它写成“完全不读”。
- 8个合成 DAG 的独立全路径枚举确实独立于 BFS；重复 child、共享节点、根坏点、不可达坏点与全动作 union 均有覆盖。25个精确标量对、2行归一化例、7个非法输入只作工程资格，当前我未运行。

后续完整 runner 应继续绑定：原 H succeeded/exit0 与完整 durable 日志；建议在现有 manifest pin 之外显式核 timed_out/cancelled=False 以及 log_synced=True（若实际接口提供），避免报告把未检查的属性算作执行门。文件父目录的先 lstat 后 open 并非敌对并发下的原子 no-symlink 证明；当前按固定只读资产和全内容 SHA 解释，不扩为通用防竞态沙箱。
