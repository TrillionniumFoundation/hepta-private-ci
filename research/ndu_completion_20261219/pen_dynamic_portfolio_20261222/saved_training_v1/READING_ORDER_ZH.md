# PEN 两阶段动态策略：保存数据薄入口

本包仅交付源码；未运行八例、训练、模型、H 或宿主命令，也未改普通 ref。原 a66856 训练核和八例保持原字。原 fixed48/UJI200 包不变，未读取 UJI 新标签或结果。

## 读取顺序

1. pen_dynamic_saved.py：原 Teacher 全 1280 行、真实 stop4/6/8 数组与原 paid 费用接合；B256 三次拟合和四对参考。
2. run_saved_dynamic.py 与 ENTRY_PARENT_DELTA.patch：沿原已审 NumPy saved outer，补 HEADS 首末核、三阶段实际持久化、所有完成输出复核及尾部失败门。
3. EXECUTION_PLAN.json、BUDGET.json、ARTIFACT_INTERFACE.json。
4. SOURCE_FREEZE.json、INPUTS.json、HEADS_BINDING.json、RUNTIME_BINDING.json、AUTH.template.json、REQUEST.template.json、MATERIALIZATION_MAP.json。

完整目录是 21 个冻结成员加 SOURCE_FREEZE，共 22 个 native 文件、232409 字节。原 Reader/Epoch、Teacher/footer、同 μ Fraction gate 保持原字。原 Owner 不被替换；本次 saved-only H 没有子 Owner 或模型调用。

## 固定科学顺序

先做八个既定纯检查，再固定 FAMILY。读取 13 份原元数据与 16 个 Teacher 分片，全部原始 stdout/footer 和 1280 行费用核同。旧完整 LABELS/QUALITY 已暴露的事实保留；只有原 pair [256,512) 的特征和标签进入三次新拟合，cal/test 不拟合。

永久 HEADS 采用原实际 14168 字节文件，SHA256 6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27。stop4/6 使用该新 F64 头；stop8 保留原 paid F32 输出。没有新 decoder 拟合。

STAGE64 与 STAGE46 各一次拟合、写入、fsync、关闭、全读回后，才由其实际冻结选择产生 STAGE44 targets。STAGE44 和最终 DYNAMIC 同样持久化并回读，FIT 写完才评 cal128。完整失败前缀保留，不自动重拟合或扩大资源。

校准只选既定静态对照，并对同一冻结候选核两套同 μ 门；每输出错误非增，联合 moment 严格改善。cal 拒绝时输出 cal_rejected_parked。无论是否拒绝，固定 pair256..259 的保存数值参考仅作诊断，不授权执行被拒策略。对应 global digits512..519，来自 teacher_06 的第32..39行（每片80行），不复用旧 pair0 索引错误。

## 有界执行与证据

新目录为 dynamic_saved_source_v1 / dynamic_saved_run_v1，AUTH_dynamic_saved_v1.json 独立 create-only。拟议 H600 秒、work480、收尾540、512 MiB、CPU100；这不是已观测足够。普通 Reader 128 MiB 与原 Epoch 2 GiB 读取账分列。

正常路径 132 次普通打开、完整分块加 EOF 读取最多283次；普通请求字节上界53943796。13个输出上限合计19567544字节，写帽从原16 MiB明确增为32 MiB；RESULT帽12 MiB。源/运行时、哈希、转换、序列化、磁盘与数值库工作不计作零物理成本。

所有11个已完成科学/资格输出在 RESULT 前再全读一次。RESULT 为脱离可变内存的快照；MANIFEST 与最终 stdout/原 H 和双 EOF 合并验收。晚期 fsync/close/超时不得凭先前 RESULT 真值接受。

## 后续真实原生接入

ARTIFACT_INTERFACE 明确三stage/43312字节 PNPDY、四条 parity、原13686字节 FIT 与新 FIT 的区别。未来原生调用仍须完整独立编译、协议资格、同线程数值环境、实际训练 H0 与 cal adopted=true；其 actual 全为 null。输出中的语法 pin 不能替代 Root 对原件的完整验收。

训练复用 B 样本只是经验拟合；特征尚无一般充分状态证明、风险预测不是置信上界。当前只实现固定有限终端 entropic 任务，不宣称一般连续递归 NDU、多模态最优、HIA 新能力或物理成本通过。
