# 旧 Colab collector 的正式围栏与原 request-id 回收

## 结论

可在正式管理围栏成功后，经正常 CLI 原 request-id 作 collection/reconciliation。这个步骤只恢复既有数据，不授权重新 execute、submit、allocation 或训练；H collector 的历史未知必须保留。源码支持这条操作路线，但不保证旧19件仍可取回。

固定原 H 身份：host rog；job 1a286b7e60c-774e-3caa；digest bdf224da69a125fc87d219de9deea64f5a7bcdf54b48a3c4c8656b70bdfc059d。Root 给出的 jobdir/unit 缺失与 science REMOTE_TERMINAL 是输入观察，不是“历史未运行”的证据。本审阅0 H、0 adapter、0进程、0凭据读取、0服务变更、0 ref。

## 已读源码和边界

- 安装 base 原件：hepta-private-ci blob 7b440647992d6a19747b72552a3be602a9542584，115383 B，SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9。本次完整读了相关 Store/锁、inspect/observe、collect、retire_absent 调用接口、retained-output、release/finish 函数。
- 退休参考：hepta-runtime@9c0ebc58cbd79907a56b9d5c2d1d84141f707a11，hia/authoring/public_process_retirement_query_v1/reference/launch_retirement_observed.py，blob f56ed2618c0eda7f877ce7716c8dd58c1ff5c641，15970 B，SHA256 eaabdc3065ec4650625ff375bbcf9683d16357a42a40f257109d60f3bfe031ef，全文读取。
- 旧START：hepta-runtime@09464736e815940ee4c5bf91d36f6c84a3faee2c 的 src/mcp/runtime/jobs.rs，blob7b9ca9d1c00f31411265c1dc26a18ead79907ec9。精确提取START_CODE为43190 B/SHA256 b4a01e3fb1f7f24b174948d804dab7857e339900d36f29436e1023750166c2ec，读取了其锁与拒绝分支。
- 当前公开 process_retire_unobserved 参数为host/job_id/expected_request_digest/acknowledge_historical_unknown；仅读合同，没有调用。

参考源码与旧helper匹配不等于当前MCP完整二进制已绑定到该commit。当前main普通jobs.rs没有这项管理入口；正式工具实际回执仍是部署行为的准据。Root已取v13 bootstrap/adoption/发行manifest；本次没有其完整Git blob，未冒称复审整个发行闭包。

## 正式围栏的必要条件

参考函数只接受launch_unknown、固定旧helper SHA、完整原目录/job/unit/host/digest及明确acknowledge_historical_unknown=true。在同一个原launch.lock下排他操作，目录只准launch.lock/launch.json，任一workload artifact均拒绝；不删原件、不读业务输出。

新launch.json以O_EXCL创建，完成文件/锁/目录/父目录同步并同身份复读。已有合法围栏仅重核与同步原不可变文件。旧START在同锁下遇到无request但已有launch.json会拒绝提交；已有request也不重复启动。由此得到未来围栏，而不是历史无执行。

正式管理成功必须同原身份，并保留：
future_original_launch_fenced=true；retirement_publication_confirmed=true；
historical_execution_outcome=unknown；current_process_quiescence_verified=false；
business_effects_reverted=false；original_request_must_not_be_replayed=true。
之后只读status/read的authority_scope=current_fence_only不等于旧进程终态，也不能取代管理durability ACK。

若原status变成运行/终态或发现workload artifact，沿原身份观察；不能删除原件、改权限/digest以满足退休条件。退休unknown时只做同管理身份的正常reconciliation，不把它当成功，也不重新start旧H key。

## 正常原 record 与 collect 的最小检查

1. **保持原身份。** 在原ROG/原用户/原正常CLI/原账户和state-dir上，使用原router request-id；不新plan/execute、不切账户、不新建空state-dir。核provider/account/digest/provision_key/adapter_job_id/intent.artifacts不变。H job、router request-id、adapter_job_id、provision_key分开记，不能互相替代。
2. **当前输出分支必须fresh确认。** outputs不存在/空时，collect走原adapter状态和完整fetch：先status --local，必要时正常remote status；仅terminal且cloud_execution_stopped=true后按intent每件fetch，并对adapter与原manifest双重核bytes/SHA。Root过去一次inspect无outputs不能自动当成现在无outputs。
3. **truthy outputs的具体缺口。** base1778进入verify_retained_outputs；1684–1711只核已有entries非空、路径、bytes/SHA与terminal，不核files名称集合等于intent.artifacts。若已有outputs只有logs或不全files，该支路不补fetch，可能直接进入release。因此进入前须独立核19件齐全；若truthy却缺件，保留现状，走正式支持的原身份恢复接口，不能手工清空outputs/改账本/换state-dir。
4. **遵守正常锁。** request lock最多1秒，account lock最多120秒；ACCOUNT_OR_REQUEST_BUSY应保留，不删除锁。inspect也可能正常retire_absent更新router账本，不是严格纯文件读取。absence证据不充分时已读base回落原observation；不能注入替代retirement模块。
5. **真实collection预算。** CLI默认64MiB、允许上限1GiB。应从原19项manifest求和，核原获准max-bytes及空间/外层时限，不能拿默认值应付约529MB，也不能擅自扩大云profile或拆payload绕限。90/150秒是各provider调用期限，不是19件合计总期限。新的H管理调用可有自己的正常执行身份，但旧science/router/provider身份不变，原H围栏继续保留。
6. **输出与release分开验收。** fetch路径先核所有原件、保存outputs及artifacts_verified_and_retained事件，再走正常release。已有release started/unknown时调用原manage reconcile，不无条件重复release。分别保留19件/日志完整性、原science outcome、collection状态、release状态；任何一个成功都不自动代表另外三个成功。
7. **终态早返不等于字节验收。** collect对COLLECTED/REJECTED/CLEANED_NOT_EXECUTED/EXPIRED/RETIRED_REMOTE_ABSENT直接返回，不重新hash。CLI ok=true也可能只返回这些终态，不能当作数据齐全或科学成功。原件缺失/IntegrityError/manifest错误继续如实保留；runtime-not-found本身也不证明原数据销毁或历史未运行。

## 准确存储路径

base985–988默认self.home=Path.home，state目录为~/.local/state/hepta-compute；Store899–938用router.sqlite3的jobs表存原request_id对应data JSON。因此若原CLI没有显式--state-dir，ROG的准确数据库路径是：

`/home/qian-qi/.local/state/hepta-compute/router.sqlite3`

原输出目录是：

`/home/qian-qi/.local/state/hepta-compute/jobs/<SHA256(原request_id的UTF8字节)>/outputs`

这里没有由base普遍维护的独立record.json；outputs/router-receipt.json仅在finish_collection时写出，不能拿它覆盖中间状态。正常inspect是读取/协调当前原record的入口；不要直接编辑数据库/WAL。若原launch显式指定state-dir，就以那个原值为准，不换到默认目录。

## 验收边界

本审阅支持的最小序列是：正常原H reconciliation → 正式未来围栏成功及原文保留 → 同原CLI原request fresh检查 → outputs absent或19件已齐的合法分支 → 一次有界正常collect → 分别验收数据与资源结案。没有实际发起其中任何一步，没有证明可取回19件，也未修改原profile、凭据、锁或历史。
