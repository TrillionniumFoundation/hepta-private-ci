# T7 冻结前根审阅

本次根审阅检查实际 `memory_math.py`、`memory_data.py`、`memory_fit.py`、`memory_assessment.py`、`run_memory_t7.py`、`t7_contract.py`、两份 native transport、最终 launcher 与 bundle 源码，以及协议、推导和成本依据。未调用 T7 学习器、实验任务族采样或 native 内核。

25 份 source manifest 输入逐一核对字节数与 SHA-256；418,045 字节 REVIEW_HANDOFF.tar.gz 的摘要与60个普通安全路径项核对，归档内25源文件与当前交付一致。先前三轮结构/有限算术与真实局部 child cleanup 资格由代理执行，根没有重复执行这些资格或把它们称为科学实验。

## 冻结身份

- source lock：`cadbc6a14a45853ac11c75e202d5f0cff2dffd5b39b86e030ff04a96adc0cc95`
- cloud entry：79,585 bytes，SHA-256 `9133f9ccf77dc12528d5397450061a9fb952c10750c51bc4c7ea5c1bac29cbe7`
- source payload：52,944 bytes，SHA-256 `aace1bfa1edbb33288b139aed5a4e0bf2ea67c49ac169a3a8ab9ed66a442608c`
- frozen bundle含26文件、165,886 bytes，其中一份为source lock。
- root只运行打包冻结程序；先推送最终完整冻结源码，再创建云作业。

## 数值与机制判断

共享特征是(u,v,c*u,c*v)，不是互不影响的一热任务查表。当前gradient为half-MSE的准确dyadic导数，逐步nearest-even到Q32；固定native增量与独立整数参照逐条相等。最大bank、梯度和补偿界检查失败会终止，不能靠projection修复结果。

采用slow候选后的F补偿恰使hot权重和不变。该恒等对任意合法候选成立，所以hot恒等本身没有证明巩固成功；必须看清空F后的durable误差及保留/重学矩阵。所有五臂使用同一输入顺序、查询、函数类和6次四标量更新/块；fixed replay真实使用全部更新，fast-only是计算后固定拒绝的机制消融。

候选、完整native日志和所有120流先持久化/关闭，FIT_COMMIT后才语义读取Evaluation；整个进程仍能看到生成与hash阶段的Evaluation字节，训练函数也先验证未来Train/Select的结构。没有独立数据保管主张。

## 解释必须保留的范围

主对照同时改变时间尺度、更新bank及teacher目标，测的是整套机制。always与guarded才主要分离采用门。Select每任务8例反复复用，门是点估计而非统计界；真实Evaluation改善和拒绝诊断均保留。

四维稳定目标、给定context及正确交互特征提供较强先验；不证明深网长期可塑性、概念漂移或自动表示发现。缓冲算法最多16条，不意味着保存全部审计历史的进程只用常数内存。

主要终点最终四任务等权，每family一单位，24family配对bootstrap。次要old-task deterioration按旧任务—后续块观察等权，A/B/C/D分别贡献6/5/4/3次，共18次，不是四任务等权。首次/再访的初损失、末损失、AUC和斜率一起报告，避免将低初始误差造成的小增益误读为失去可塑性。

## 执行边界

child wall480s/CPU240s、最多5s清理，outer540/profile600。限额基于已观察T5/T6成本推算，不是T7已运行时间或保证。正常及异常已取得handle均finally观察/必要killpg/reap，未知spawn/exit不把活跃输出称为冻结归档；外层强杀仍依赖runtime处理进程组。实际归档耗时另在hepta_t7_archive_receipt.json，须和tar.gz一起收集。

本次没有生产owner、签名、采用授权或HIA forward。实际结果与源码冻结分开提交，无预设胜者。
