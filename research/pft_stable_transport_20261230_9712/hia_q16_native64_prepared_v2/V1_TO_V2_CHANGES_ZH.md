# V1 → V2：独立实验的最小协调变化

1. V1 不改：四 artifact 已注册，core_admission 实际 proved；emit 因原 context 总wall过期拒绝。encoding/evaluate 未派发。V1固定59原件、原不正确字段预期及Root补记均保留。
2. V2 复用这四 immutable artifact，登记次数0；采用六个全新固定 v2 request_key。仍同一Core/workload/objective/cost/profile和300s/10s/256MiB。
3. 已知 raw5120B 与 canonical5119B 仅差末LF，事前固定。source/context import绑定raw；diagnostics两摘要、candidate、proof及build绑定canonical。不是运行中修改数值门。
4. 静态源码、64literal对应、预算、请求模板和检查器全部在新context之前准备。context内不做Git/文稿/discovery或跨代理人工审阅。
5. 正常 terminal_result reconciliation 在同一有界驱动内顺序进行；accepted不当失败或成功，unknown保持原host/job/request，最多一次原job wait。失败后不换key，不重开context。
6. 三个critical JSON先完整核SHA，再准入下阶段。完整proof typed checks保留；独立retained receipt/evidence、measurements及ledger在链终态后收取，避免原V1大部分预算被客户端整理消耗。
7. 主函数完成不宣称64词通过。另一个已提前冻结的纯JSON检查器核完整128 VM/128native和两次build；完整object/ELF字节另外收齐。
8. 未增加Core opcode、validation白名单、预算、word、warmup或资格套件。未安装/改live服务，未操作V1过期context。本包为source-only，不是V2运行结果。

所有协调错误保留attempted、完整已替换参数、原raw、最后typed及partial成本；缺CPU/RSS为null。源码中raw-response保全先于field校验。受信JavaScript rt和会话store并非抗恶意接口安全边界，store丢失不意味着操作未发生。
