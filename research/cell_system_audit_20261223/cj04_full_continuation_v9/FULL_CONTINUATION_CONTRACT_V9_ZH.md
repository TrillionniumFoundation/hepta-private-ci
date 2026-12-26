# CJ04 combined full 的 V9 单次接续合同

## 状态与范围

V5、V6、V7 full 三次实际作业均收到取消，原终态为 exit -15、cancelled=true、timed_out=false。第三次 full 原 job 1a2a5996396-d253-171c8 在编译中断；完整原 stdout/stderr 无 Nextest run/测试结果，未产生本阶段 COMMAND、JUnit、gate、RESULT。目录中 PRIOR.junit.xml 是已完成 Agentd5 的原报告，不能当 full 报告。取消 actor/reason 未记录，不作归因。

只读诊断 job 1a2a5a598ee-d253-172d2 实际退出0，核实两个原PID、PGID、exact unit均无残留；36候选、95guard、11137文件、工具与外部配置保持原身份。5157份 Cargo fingerprint metadata 仅记录现有缓存，不能证明任何新测试通过。当前源码仍为555b+既定overlay，不把ae等后来发布头算作本片已测源。

V9只有一个原combined full命令。12项定向原件继续按原身份继承：Neuron5来自V5、Worker2与Agentd5来自V7。它们的原targeted命令不会再次运行；原combined full正常覆盖同测试名是既定全量范围，不改成三个独立单包命令，因为这可能改变feature合一。

```text
just test -p codex-hepta-neuron -p codex-hepta-infer-worker-host -p codex-hepta-agentd --locked --retries 0 --test-threads 1 --status-level skip --final-status-level none
```

保留原target/Cargo缓存、default profile/features、Rust1.96、jobs1、testthreads1、retries0、CLI fixture来源797。缓存中的部分编译不是新增资格，也不重写原取消目录或RESULT。

## 授权、前置与不可续期预算

新request只从V7增加两个辅助源、八个原件pin、full_continuation字段，并更改版本/新结果目录。原253项静态输入、16个runner、source、环境、三包命令、限额和phased_ordinary原表逐项保留。旧request的历史status字符串作为原字段继承；新full_continuation.status明确为未执行待审。

ROOT GO须唯一允许ordinary-v9-full，并精确绑定原Agentd5完整predecessor、第三次取消诊断与原SESSION。新driver先检查该GO，再用原V7的不可变request身份校验SESSION和已完成predecessor；该兼容参数只用于原件校验，不能授予执行。

继续使用原SESSION.json、原flock、原CLOCK_MONOTONIC/boot-id/time-namespace和deadline=1606249480746203。它从原V7 Worker开始连续计量，包含Worker、Agentd、被取消full、所有阶段间等待及本次诊断/审查等待。V5/V6的1034014ms仍额外计入7200000ms总预算；V7取消365202ms已位于连续SESSION内，不再重复加一次。只读诊断采样时剩4099.454610882s，这不是新的额度，也不保证批准时仍有这些时间。

沿用原outer上限6166s/8GiB/CPU200/nice5；原内层SESSION截止更早时必须先停止。SharedDeadline在实际dispatch前和结果封存前后核对原截止；不新建SESSION、不改原起点、不扩大deadline。过期直接失败，任何未完调用保持未知。新attempt仅在root明确审阅GO后启动一次，失败/取消无自动换key重投。

## 最小接线

- full_continuation_origin_v9.py：核旧request/新增字段边界，第三次完整原cancel/exit/witness/launcher/source/日志/无新结果，实际dispatch前再查原PID/PGID没有残留。
- run_ordinary_full_continuation_v9.py：使用现有SharedDeadline与现有原body(full)，原body继续核12名册、继承三段原件、真实三包命令、完整source前后guard、原native ignored SKIP。只把新stage/result放ordinary-v9-full。
- 原run_ordinary_phase_v7.py、ordinary_phase_budget_v7.py、所有36产品/测试候选均不修改。

本片仅ordinary测试，MEM使用已声明LiteralPort/scorer/signer夹具；没有真实HIA f0、native VM、训练或数据效果。仍须随后原16f0 native资格，但其执行尚无授权。

## 后置适配与失败保留

旧V8后置helper明确只接受成功ordinary-v7-full；本次该目录已取消，所以旧helper仍不可使用。后续必须独立冻结新适配器，读取实际ordinary-v9-full RESULT及其原runtime四件，逐一绑定原SESSION、12target、三包full、零重试、真实native SKIP和三次取消。只有root在实际full成功后另给native GO才可进入该阶段。不得给旧V7取消目录补写PASS，也不得让只读诊断PASS替代测试PASS。

交付保留：原第三次job全部非锁原件、原full目录及stderr、原两次取消引用、V7 Worker/Agentd原成功原件、诊断源/回执/完整source与fingerprint快照、本次新source/协议/manifest/差分。root此前V8请求只读比较job1a2a59d6c26-d253-17213的原106104B stdout与10件metadata亦保留；它不是新资格。
