# 原SESSION内最后一次combined full：V11（未执行）

V5/V6/V7 full/V9 full的四次取消全部保留。V9 full原job1a2a5b2bd90-d253-173ab实际cancelled=true、exit=-15、timed_out=false；完整76450B stderr停在编译Agentd。R2只读检查无Nextest run/测试结果，当前配置JUnit和本阶段JUnit/COMMAND/RESULT均不存在；源/工具相同、无残留。精确unit journal只显示失败退出与CPU625.164s/wall632.158s/7.5G原显示值，actor或资源机制UNKNOWN，不推断OOM，也不推断“接近编完”。

保留首次诊断本身的FAIL：它错误地强求与V7相同的recipe signal15文本。R2仅将该文本改为观察字段，未改真实cancel终态/源守卫/零测试判断；两个诊断源和结果均作为输入固定。

## 唯一改变

从V9请求只新增一个run_ordinary_full_final_v11.py、六个原件pin与last_full_interruption字段，并更改版本/新结果目录ordinary-v11-full。原18helper、261静态前缀、36候选、95guard、11137源文件、工具/CLI797 fixture、原target、原default features/profile、jobs1/testthreads1/retries0、原三包combined命令完全保留。

新driver先严格核V9 request与第四次取消的原目录/完整runtime/witness/launch/首次诊断FAIL，再复用原V9来源检查器、原SharedDeadline和原body(full)。原5+2+5 targeted只继承，无新增单独targeted运行。最后一次的语义由request和root GO各自显式声明；没有自动重派或失败换key逻辑。

## 原预算不变

继续同SESSION、同flock、同CLOCK_MONOTONIC epoch，deadline固定1606249480746203。
V5/V6成本1034014ms原样加计；V7/V9取消和所有等待已经处于连续SESSION内，不重复加，也不删除。R2诊断采样剩2214.516706654s仅是当时观察，不是新额度。父GO等待、准备、验证都继续消耗原截止；实际dispatch若已过期必须在Cargo前拒绝。
outer沿原6166s/8GiB/CPU200/nice5，内层原更早截止有优先权。此为原截止内最后一次attempt，不得据新version或新结果目录建立新起点。

## 授权与后置

新ROOT GO只允许ordinary-v11-full，精确绑定原Agentd predecessor、原SESSION、第三/第四次取消诊断，并必须有last_attempt_for_original_session=true。实际结果只有原命令通过、原native SKIP、完整source前后guard、原预算核对且外层真实exit0后才可算完整ordinary通过。
没有native/fix/fmt/collect执行授权；V10仍只能理解V9成功，而该成功不存在。先取得V11真实结果，再由root决定最小后置接线；本片不提前扩展它们。
预注册12target与16f0 native名单均不变，本次新增native/VM/数据/训练均为0。四个原取消、两次只读诊断与其成本分别保留，不将artifact-only PASS当测试PASS。

静态初稿在冻结前发现main/print残留V9标签，已改为V11并留run_ordinary_full_final_v11.pre_freeze_draft.py；初稿未运行。此修正不触碰任何旧frozen源。
