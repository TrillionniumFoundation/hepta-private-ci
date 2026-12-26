# A4 B1 前瞻成本边界：独立静态复核 V1

结论：**GO_STATIC_WITH_LIMITS**。本次所审源码中未发现阻断 root 已选 B1
边界的确定错误；不等于运行资格、正式研究 GO、原全历史成本缺口闭合或科学收益。
0 模块导入、0 AST/数值资格、0模型/Reader/native、0正式payload读取；
没有修改任何候选生产文件或协议。

## 输入与范围

候选根：/home/alex/work/cell-fcf2-learn-a4-accounting-b1-20261223/

- SOURCE_MANIFEST_B1.json：12319 B，f9d7b1ee3f7adb6a2e0323ec96bde0205f0e314c0b7b38603f0f3e950d1219d5。
- SOURCE_REVIEW_INPUT_B1.json：24327 B，f8d40d1c90d14f887814169a05500a7c0afc61f540b8ab7608cffd163eaec3db。
- SOURCE_DELTA_B1.diff：48745 B，498e036d968880afb3744511756f0ff6d5bcc18f793898381a44e59d8e3a77aa。
- 旧 V3 清单：e970659619b748c6df872a92f669003f9bcd8f11ec9d799e48b6106957f14091。
- ACCOUNTING_B1.json：4202 B，1f868313858517a9da221cc2442ff7be367107a3fe83ec547579119f7736d168。

完整阅读8个新增/改动生产源及10个相关未改动模块、原→新四处接线差分、
B1合同/README/两组有限准入提议。实际读取的18个生产模块逐项匹配该清单。
清单层面比较原V3，只有science_gate、study_entry、study_driver、study_setup
四个既有生产文件改变；数值模块、unit_envelope、study_terminal与原E门
未显示额外变化。本审查没有重新执行旧20或gross2，也不将它们冒充B1新入口资格。

## 1. 新起点确实早于本轮科学准入与setup

study_entry先调用prospective_start.capture，再解析参数、核GO/input/source、
configure原runtime_owner并写B1_ORIGINAL_START。起点之前仅为固定测量bootstrap；
不声称包含解释器/h监督进程启动。capture保留其真实CLOCK_MONOTONIC值，
而非拿后来的snapshot复制成更早起点。

initial_shared把原探针绑定到首次EnvelopeBook snapshot：
同cgroup、clock_id、boot/time namespace、controller/supervisor PID、
parent PID、start-tick身份、允许的两个PID、quota/memory必须相同，
CPU与单调时间必须不回退；after必须quiescent。
因此end-start与CPU差是本次真实观察区间，不从历史Unix时间重建。

book.bind_prior的旧字段名没有改变这段的性质：
对象显式标not_historical_prior_work=true，保存完整before/after和历史说明。
book.last仍为实际首次snapshot；此后的history读取、asset检查/复制、
模块载入、依赖激活、curator及profile/schedule留存，都由下一shared区间接续。
study_driver必须接entry提供的同一book，不能重建测量起点。

计量边界仍有明示限制：CPU计数先于wall timestamp采样，不是原子同时快照；
物理写入未知；cgroup peak是保守树内存依据，不是精确RSS。
最早参数/GO/owner失败可能尚不能写本地B1_START，原h失败与原日志仍是所需证据，
不能由此宣称0成本或COMPLETE。正常后续失败分支保存原起点并标UNKNOWN。

## 2. 历史UNKNOWN没有被投成0

science_gate必须使用新的inputs.b1/go.b1和accounting_mode，
直接拒绝三个旧prior输入键；不能把旧V3格式换一个值静默继续。
新GO绑定accounting contract、asset manifest、history inventory与独立curator GO。

historical要求historical_total_active_ns为None、
raw_to_result_complete=false、unknown_replaced_with_zero=false、
inventory_exhaustive=false，并核原范围报告FilePins。
原共享准入shared_costs.py保留，B1不调用它，也没有造它要求的COMPLETE历史行。

ORIGINAL_ADMISSION与ACCOUNTING_SCOPE_B1继续输出历史null、
原raw-to-result=false及当前估计对象说明。records起点不掺历史行，
新book的首段正数/零数值只表示当前实际样本差，不代表历史成本零。

这里的历史清单仍是root审阅的离线元数据：
代码不能仅凭known_failure_originals_retained布尔证明全历史遍历；
合同已明确不作exhaustive声明。最终实际清单必须绑定已审原报告和保留失败，
不能以任意两份可读文件替代。这个输入事实审查尚待实际config/GO，
不是本源级复核已经验证正式输入存在。

## 3. Asset处理没有偷做预处理或提前读E

assets核精确角色FilePins、source manifest、curator/qualification依据；
复制只能按固定列表，目标位于新assets目录、create-only、原/目标字节相等，
数量与总字节有界。实际read/hash/write/fsync均发生在新起点之后。
随后检查所有非payload资产；prepared角色文件只比较原curator元数据的完整等式。

因此新复制没有被称为source编译、normalizer拟合或raw preprocessing。
原T1 normalizer仍唯一，源archive和prepared payload仍是条件资产；
以前跨机获取和构建不被标成本轮测量已覆盖。

CuratorInputs构造仅读原结果/profile/normalizer，不打开E输入或标签。
其原_role_bytes的E门与bind_unique_e_release保持：
须真实chain进入E、有56/112 release事件及原release receipt绑定。
新asset元数据路径本身不会触发deferred E payload读取。

## 4. 独立curator授权与费用接线成立

study_setup调用新catalog_setup，未调用旧curator_catalog_entry。
新请求要求单一固定输出、60s期限、独立GO；parent检查GO角色、
label export许可、原source/result身份以及0模型/训练范围，
再调用原process_once的一次Popen/wait/失败留存路径。

child重新核study GO/A2真实资格、原dispatch、curator GO与实际parent
PID/start ticks/parent PID/boot/time namespace和同cgroup。
原curator_catalog.create再次检查独立curator权限，读取V1/V2/E标签作
结构身份目录，输出ID/hash和原件pins，不给learner返回标签或特征。
它没有模型、Reader、HIA或优化器路径。

父控制器在同原cgroup中等待并核子进程exit/status、原input/result/catalog，
连同输出解析和PARENT_RETAINED写入都在shared连续区间内；
没有用child timer当父完整setup总量。原input->独立GO->study config/GO依赖
没有形成新hash环。独立curator的单独授权仍需root最后签发。

这保持了原E语义：curator角色可以在选择前读取标签以冻结身份；
learner仍须112个终态后唯一E释放。这不是OS保密隔离证明，
也不能用新子进程目录当外部调用的安全认证。

## 5. 56/1200、单位失败与末端留存保持

unit_envelope.py与study_terminal.py本次读取的SHA均为原gross2版本。
budget条件仍为56*G_u+S<=56*1200e9；已知shared按ceil(S/56)扣准入余额。
新起点至首次snapshot的setup进入S，此后shared/units连续分段；
不把phase再加到gross。

study_driver的bootstrap、两代固定顺序、release_and_e与三个独立E slot
未改变数值逻辑；E前先看112终态/成本未知和违规，再采shared检查56预算，
release写入后还有原余额门。最终仍以完整shared与56项预算复核。
原fail-stop、UNKNOWN prefix、sticky非quiescent与失败分母规则未在B1放宽。

ACCOUNTING_SCOPE_B1在retain前写出，故包含在最终科学shared区间。
原retain先保存COST_RECORDS、CHAIN_EVENTS、SCIENTIFIC_RESULT，
再取finish_shared的最终科学sample。其后GROSS/measurement输出为原明示
instrumentation尾部；最后8192B terminal及60s尾门/外部h权威终态条件未改变。
不能把这一例外扩大为任意科学核验或保存。

## 6. 可进入下一审查阶段的范围

允许本静态结论支持root继续审精确人工准入runner与实际config；
它不是启动正式HAR、curator或新增模型调用的授权。

FINITE_ADMISSION_PLAN_B1的两组提议与新增边界相符：
真实无模型h origin绑定，以及人工history/asset准入与create-only复制；
原20/gross2不重复。具体case/runner尚须独立冻结后审阅，
不能把“提议”改为已通过。实际host/资产路径、历史清单、两个GO及依赖
仍是正式执行前的必要输入，不从本报告补填。

完成后也只可称固定资产条件下本轮前瞻科学过程的已记录完整性。
原raw-to-result成本缺口、历史总投入UNKNOWN、未知物理IO/精确RSS、
普遍RSI或生产采用均没有在此被闭合。
