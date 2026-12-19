# 当前正常 Colab 入口与神经训练迁移审计
## 结论
当前实际正常入口已经完整闭合到 Colab submit → ledger → SDK payload → remote runner。它支持受任务身份约束的源码执行及声明产物收件；本次 LP V2 的237项通过、16产物正常收回是有效实际证据。同时存在两个具体迁移阻断：当前 Colab 请求拒绝私有输入；实际资源链没有实施/认证 desktop 原1GiB内存组与单CPU配额。两者不能靠修改科学 guard 或套用历史release解决。
公共 Git 0.1.1 只是先前参照，本结论改以 ROOT 正常读取的实际部署全文为依据。此报告无H、无候选/模型/AST/进程执行、无ref更新。
## 1. 实际入口与来源
|角色|不可变 Git blob|字节/本次阅读|
|---|---|---|
|compute launcher|8f6a2a547da5c005a1fb036445a429c502c1ee3f|468，全文|
|bootstrap|1b34a13a2bd9b4b243d7f7930d2782e667137309|4277，全文|
|adoption|91f279cbcf0e0c18eb67d14d1ce9bd3c1c33d60b|24507，385 LF行全文|
|base|7b440647992d6a19747b72552a3be602a9542584|115383，完整身份；输入/调度/执行/收件相关函数全文|
|runtime-files|62f08c2f9fbf58779b4181c2eb985003c5ab80ea|1553，15项及base/adoption SHA核同|
|Colab account入口|94fc7230dac4c835ec0f92427bfddeab02802c6f|1026，全文|
|dispatcher|8836bfe6a124a3457e038d09f840ad284c4e72f7|25558，522 LF行全文|
|release-map|c86124f03985e015d412ba2013eb2315c965ae28|12509，全文/JSON独核|
|当前account_launcher|2ee8eab5e18cfafb3097326636251120ea5aee28|9050，185行全文|
|当前hepta_colab|cecd2673c5976f816f334afce68f6f603a80bd19|48719，1021行全文|
|当前resource_profiles|0f1244b4ad9fc9041b976fa5c521abaad0e75494|2591，71行全文|
|当前remote_runner|c0f712d8144b0636fa3924c79a3f211635e5d627|11401，259行全文|
compute固定v13 bootstrap导入adoption，manifest逐文件绑定15个受信模块。当前job_registry.current为research-30ec7cd-20261130，目录/home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd。四当前源码SHA均与release-map逐项相等，control的base-release/closure域分离SHA也独立重算同。
dispatcher schema2仅将manage送独立control闭包；科学run按current或既有ledger原runner选择，不允许借历史WSP/private-input release给新任务。submit parser仅key/code-file/artifact/wall-seconds；没有输入、资源profile或任意runtime选择参数。[dispatcher161–200,356–404,476–505]

## 2. 私有输入能力的准确范围
统一CLI虽列--private-input-manifest，adoption plan112/133仍调用base.validate_provider_intent。base348–349拒绝Colab的私有manifest、Kaggle输入refs及显式internet选项，execute1556重做检查。普通Colab只allocate→同所有权bind→submit源码→run。[adoption79–168,257–263；base1517–1629]
private-inputs-review-v2具体为task绑定私有manifest：1–32平面文件、每件及总和≤64MiB、完整bytes/SHA；ready原件必须同account/task/intent、私有dataset version1、远端效果已知。exact-mount只在三个固定/kaggle/input布局中要求唯一根，NOFOLLOW/regular/前后stat/全字节验证，再执行原source及出attestation。[base165–319]
adoption新增路线固定Kaggle/tomas/cpu，另明确拒绝扩展输入；diagnose-inputs launcher特例也不是Colab输入入口。SDK Provider.write_bytes在当前adapter仅用于≤65536B取消标记；通用ContentsClient.upload的存在不构成已审私有数据传递契约。[adapter575–586,940–946]
显式internet拒绝不等于Colab平台无网络，计划标provider_default。不能把source自行联网、嵌入私有bank以逃避源码上限或旧任务目录当成支持接口。正当新增功能须完整任务绑定输入inventory、私有性、同owner、执行前逐件hash、未知上传reconciliation及独立attestation；不能仅删拒绝条件。
## 3. 当前真实资源链
|环节|实际消费/实施内容|不证明的内容|
|---|---|---|
|resource_profiles|legacy=(600s,32MiB,8MiB)，research=(3600s,128MiB,8MiB)，字段仅wall/artifact/output|没有memory、CPU、affinity、nice字段|
|account_launcher.scoped_profile|核原provision record、资源contract、profile_hash及账户/runtime身份|不允许任意profile路径覆盖|
|Ledger.submit|request hash绑定完整profile、原source、artifact名单、wall与runnerSHA|不是云资源组创建|
|Engine.run446–450|将wall_seconds/max_artifact_bytes/max_output_bytes送远端|没有内存/CPU配置载荷|
|remote_runner|先验上述字段；子进程硬FSIZE；0.1s轮询wall/双流大小；TERM/KILL进程组|没有memory.max/cpu.max/CPU affinity/nice或AS/CPU rlimit|
当前runner仅1次setrlimit调用，设置FSIZE。进程组清理不是资源cgroup；wall从Popen后计算，结束后的清理观察/哈希/出版不由同一polling deadline硬包住。不存在从这些源码推出远端1GiB聚合内存或CPU100配额的依据，也不推断平台没有其他限制。
research profile较大只是一项封闭可选契约，不是本轮授权扩容。当前hepta-compute自身仍拒绝Colab wall>600，正常submit无profile selector。本方案坚持≤600/32MiB且不修改profile/map。manage默认实际选哪profile若需进一步精确认证，唯一追加源码为release-map.control.directory下manage_colab.py；无需读历史WSP科学源。
原desktop父ae470在检查有效cgroup memory.max≤1GiB、cpu.max≤1CPU后，另设置nice15、单已有affinity、CPU480/481、FSIZE4MiB。普通RLIMIT_AS或单核affinity不能替代前两项含子孙的资源合同。需要实际作业绑定的有效cgroup路径/挂载/限值证据与受支持的组约束实现；仅当前源码或云availability无法补齐。

## 4. 封装与下一版本
输出可另冻结4个≤32MiB的整文件ZIP_STORED+索引；514项/96MiB/单件4MiB下纯整数界见附属预算，含双日志119054576B<128MiB。不是现有自动封装。父进程把硬FSIZE降到4MiB，必须由正常祖先限额下独立数据wrapper封装，仍共用600s，不抬硬界或暗加180s。缺包只保前缀。
LP V2原collect394b31ddb68df80d8b015014cca180a9e26c9f57与report abff5a875639b5123cad89d89e446da6bb361919确认237/237、16件156951B；该成功保持。迁移需新增正规私有输入契约、原1GiB/单CPU硬资源实现及真实证据、execution锁与producer历史锁分离、新环境实际接受门。不能全局替换LOCK_SHA或称+cu130等于+cpu，deterministic不推出跨build位同。无迁移PROCESS生成，不扩大外围探查。
