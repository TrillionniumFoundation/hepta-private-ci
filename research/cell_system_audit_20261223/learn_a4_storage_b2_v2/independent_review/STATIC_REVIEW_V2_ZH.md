# B2 portable core V2：独立静态复核

结论：GO_STATIC_WITH_LIMITS。三条运行路径、完整小diff、83成员manifest、附录/README和固定7项metadata名册已读。没有发现当前源码的确定性运行阻断；7项具体runner尚未冻结，本结论不代替其源码审查和root执行GO。未导入候选、运行资格、重建A2、调用Reader/native/model或读取正式payload。

根：/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v2/。
manifest：21055B /439f768a54c896725949f8ae176aa1fe21d2e1826d6977facf9b14193a004959。
diff：25110B /630418e03a1bb528739bd6c6c6a62dd5f361575e2b1f82509486e9df51446f56。

## 1. 实际改动与兼容性

对旧77/新83清单作静态字段比较：旧成员无删除，仅prospective_accounting.py和storage_contract.py改变；新增capacity_admission.py及5个文档/manifest/diff附件。五个受测模块bindings/runtime_owner/runtime_measure/cost_ledger/ledger_schema的实际新根文件bytes/SHA与原资格pin逐项一致。science_gate实际字节也不变；算法、计费终态、E释放、A2十八源/锁/二进制/旧资格均未在此delta修改。

storage_contract.portable_parent不再打开q内Pocket路径。它固定原660c…，要求明确本地FilePin的bytes/SHA同原q.parent_qualification，再由原pinned做实际稳定读取。原q保留原文。两个新role加入_roles/MATERIALIZABLE；只多允许这两份明确同字节资产，没有放宽160MiB总复制或128MiB单资产上限。

science_gate原admit_study仍调用qualified_a2，后者先保持旧资格/唯一容量delta检查，再调用新外部门，成功后才返回q。导入链为science_gate→prospective_accounting/storage_contract→capacity_admission→bindings，无回到science_gate的循环；新增模块顶层无文件或模型执行。原config并非禁止新role的封闭字段集合，新增两项不会因该处schema检查被拒绝。

## 2. 外部门真实连接

_originals严格要求13个原路径key，逐一验证raw_utf8编码后的bytes/SHA，并与all_checked_original_pins同路径记录一致、无重复；decode沿用拒绝重复键/非有限JSON的已测bindings。嵌入Pocket路径仅作为来源key，不传入open。只有明确config本地q、parent和root admission FilePin会实际读取。

_process核真实固定job/request digest/key、launch/request/H nonce、h成功/退出0/无取消超时/输出持久，以及实际argv/env/资源和原build终态。_inner核H/W/R/T/O原对象、q本地全字节与嵌入W相同，W内R/T和原command一致，build/GO/source/binary及固定原资格core相连；source-before/after一致。

时间链同原s/d且严格end<d、d−s=180s；W先PASS而O失败或等于deadline均拒绝。6CLI/2成功/4拒绝/17Reader/UNKNOWN0、无active/unverified、无重试及cgroup限制继续逐字段核。没有用此新core manifest替换原已资格的a023…，也不把6/17冒充原30/133全量重测。

我另读了实际原GO/INPUT/BUILD的全部小文件，以确认新读取的stage/status/formal_study_authorized等字段真实存在：GO2264B/ee2e43…、INPUT1336B/d8182c…、BUILD10778B/a0f473…。原root外门checker156行、其13main映射schema及实际H/O/T已另有独立审阅；本轮不重跑该checker、不冒称再次遍历89原件或重新数值验证17条Reader。

## 3. 来源信任、成本和预算范围

新gate信任root实际固定的正式input/GO及其中a2_capacity_admission FilePin。receipt内写verifier SHA本身不是执行或来源真实性证明；不能让任意调用者自填root布尔值获得生产权限。实际正式config应固定原a05d99… receipt和同字节副本。新gate只重验主要元数据关联，不重新验证全部89原件或替代原数值oracle。

副本搬运不修改原q，也不证明ROG动态执行资格。56单元、1200s、512MiB、2GiB、131072项、112终端后E均未放宽；历史total null和旧B1失败保留。新增元数据读取与materialization发生在原科学前瞻setup/shared或phase时间内，并非免费外围；此前开发/转移范围仍按原历史边界列出。

## 4. 固定7项metadata资格的验收要求

名册为1正向和6拒绝：原完整副本、parent实际bytes错、parent声明identity错、H非零、O失败、O恰等deadline、request nonce错配。范围恰好针对这次接线，0模型/Reader/native/正式payload，旧20/gross2/30-133/6-17不重跑；45s原wrapper、60s h、256MiB、1CPU、4MiB输出是计划值，待实际runner/GO确认。

名册本身没有阻断。runner实现必须让H/O/request负例先通过原件完整性门：修改独立raw后同时更新其original_pin、all_checked_original_pins对应项和最外FilePin，保留原13key及实际W/source/parent。这样错误才到_terminal/_inner/_process的目标拒绝，不能只触发未更新SHA。O等deadline应被严格时间门拒绝，不续期；可保留其他不一致，但需证明首先到该明确门。

每例完整人工输入、实际返回/异常、调用前后原件与source身份必须留存。负例copy明确METADATA_MUTATION_ONLY，不覆盖原root receipt，不进入正式science gate，不消费失败结果。当前只有计划，无runner可全文核，故不能提前声称这7项已通过或准许正式study。

独立静态结论：当前生产delta与原件schema相容，五受测模块不变，无新的数值方法或预算放宽。仅待固定metadata runner与实际有限结果；没有授权额外模型资格或重建。
