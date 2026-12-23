# Scalar-c C/D：缓存、真实权重与两个概率 profile

这里只定义源码；没有导入候选、NPZ解码、实际提案或模型运行。A/B原字节不变。引用的 model/path_law/positive_midpoint/score_math 全部机械复制，身份另列；不调用其中旧 q52 node/masses 或旧33点入口。

## 读取与同一目标

cache_io 仅读48旧分卷各12个预声明c=0字段；禁止用旧其他c的保存值选择提案。全部三seed的唯一proposal先持久化，再进行任何body重放。每input保存 g、M0、CE0区间与指数键数，精确下界在 PROPOSAL 中保留。

baseline的physical/actor probability、logits、quality、reward均须与缓存同形同dtype逐字相等。baseline exact P* law/CE由已相同字节的缓存对象复用；它不是重新近似或免费forward。另用独立actual node归一/条件质量递推核验。edited端点从真实actor数组形成精确P*；每input只使用同一完整tree，不压缩TI的跨旧token数值。

原叶reward的F64精确值用于所有区间和F64评分。指标列为CE5、quality、MAC、保存reward的期望；逐input评分再对512均值。它不重定义reward为另一舍入次序的quality−fee×cost，也不计算新pixel-error目标。新P*与原未精确归一的F64 P分开，旧q52完全不作本次接受依据。

## q+及误差门

复用已审path_law的261节点同input完整字节缓存与compiler门。每个节点保存完整counts/cache index/hit，物理节点21、两个actor端点共240；不同节点不会共享随机cell，本任务根本不抽样。

S/T/TI/I/IT逐叶整数乘积补到Q^4分母，验证精确总质量1及与P*同支持。post-T和post-I非法槽保持0，故TV上界可用25/Q。非零P*浮点叶下溢只记为F64报告数值范围；精确区间评分仍包括该叶。q+以最小1/Q^4保证正支持，源码不floor目标。

P*两端点的完整结果先持久化再调用q+。任一新law错误保留首错、原P*、尚未尝试counts=-1与显式valid mask，整体不通过；不从有效子集重新配对或选seed。零/负收益与数学界未分离属于完整负结果，不等于执行失败。

接受严格遵循DESIGN：唯一c、参考LB、逐叶偏差上界、两个端点q+ CE误差、P*/q+严格区间增益和F64报告同号均须通过。F64评分额外记录到理想区间的距离，不能把库分数接近当作 epsilon。任何结论仅限冻结CE子问题，不是一般NDU优化或部署授权。

## 工作、产物与失败范围

旧草案的400896 P*节点访问专指实际双端点核验；新增明确记录提案阶段141×1536=216576个缓存节点归一，属于原已声明提案运算的细项，不新增模型或输入。exact P*叶共983040：缓存baseline491520、实际edited491520；baseline复用避免重复。q+支持对983040、6144指标行、48 body调用和1152172032 MAC不变。

计时分区覆盖cache/提案/body/actor/audit/区间/compiler/F64/数组输出；完整loop还包括未分区的身份、参数复制、journal与异常开销。driver另计导入、首末来源/runtime散列与最终封存。算法计数不是CPU指令；实际compiler cache miss/内部整数操作、所有Linear returned/attempt、MaxRSS均保存。

每批无论成功或失败均尝试恢复原参数并导出本批数组与状态；首错原trace和恢复错误分别保存。seed setup在模型可用前失败只能由seed/global/driver证据承接，不宣称存在模型梯度或完整BATCH。输出I/O失败可继续向上游实际非零退出传播，不能把缺件当成功。

预声明候选actor文件即使收益为负仍保留为 PROPOSED_STANDARD_ACTOR；其WEIGHT_EDIT明确acceptance_pending，最终RESULT另载accepted/c_accepted。原文件、旧GRID/c_accept和生产指针均不改。
