# 八槽版本迹：真实应用资格云包装合同 V1

## 1. 当前阶段与唯一范围

本稿冻结下一次应用资格的传输、调用、计费和留存流程。冻结时应用 f0、探针、warmup、数值案例执行均为0。此前唯一Colab构建已完成，实际1次编译器f0、0次应用f0；该历史不算本轮新调用。没有重建、重新生成Core或修改17个科学源。

本轮直接调用已构建的Linux x86-64动态库，不等同默认HIA服务部署、owner接通、真实梯度来源或学习收益。本稿不授权执行；root完整静审、独立peer、普通normal plan与具体execute授权是后续阶段。

## 2. 精确输入和真实产物门

科学SOURCE_MANIFEST固定f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03。
实际BUILD_RESULT固定493f0d73aa75440f483f80e73fdd6c9d937149fea501b723f58b9834a007719c。
库90,984 B，SHA160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668。
对象79,656 B，SHA98f5fb74931f65c830df6246c29200ed5cdd2fa183788c23f18f0d4328875485。

artifact-only输入包APPLICATION_INPUT_V1.tar.gz为120,102 B，SHA89aa90e0d1ffaa6385507aad3cdcc0df44279db46520c20953b27f80e287634d。36个成员、展开499,637 B；35份原字节+一份内容索引，包含原17源、原manifest、库/对象、构建及收集原件、小型实际栈核查。打包前后所有原件逐字节不变；没有导入候选模块或调用库。INPUT_CONTENT_MANIFEST_V1.json为11,029 B，SHA3e1be6d52ae31c66f97739d2996612231b9a898510032d4a3e78a81376456201。

本次实际对象和库.text已全字节比较；15498条已保留反汇编指令覆盖79073 B。.text上的最大生成库增量栈为29,232 B（相对宿主CALL之前），不是整个Python/ctypes进程栈。实际FRAME_CHECK SHAa69069f7719fe9326dd30f79add968d505ab1ed9b8b7cea472a671e09c23f8d9。独立peer全文a94cccc39e505881b86f5cbd7a7f1aa7c0d1e7963cee58e7703c69c932d7e1f1确认同一界和ABI有限范围。包装在任何应用派发前校验这些实际产物身份及已审栈记录；不执行探针来“验证可加载”。

两份私有输入是上述包与root自行创建的ROOT_QUALIFICATION_SCOPE_GO_V1.json（≤16384 B）。后者绑定源、实际BUILD_RESULT、库、对象、栈门、220/6名册与原预算。范围GO可仅为待精确plan的代码批准；实际execute必须由root另行绑定真实plan digest授权，包装不得自行解释成可提前执行。

## 3. 原科学调用与顺序不变

只运行原run_qualification.py一次；它只启动原qualify.py一次。命令、17源、PROTOCOL及原case顺序不变：

- 152个实际输出前驱链调用，从零genesis开始，八版本各birth、fresh-read、16advance、end-read。
- 8个人工准入状态算术read，不称这些状态已由真实历史到达。
- 4个长输出容量案例，完整校验832 B以后的尾部及外哨兵。
- 56个真实native拒绝，包含重新绑定的结构负例；不以宿主拒绝替代。
- 6个宿主拒绝，0 native。

计划合计220应用f0（164成功+56拒绝）及6宿主案例，0新编译器f0、0训练、0模型、0正式数据。返回类型按原应用u32；历史编译器完整u64/high32只在旧BUILD_RESULT，二者不能混用。

实际220调用完成后，只调用原check_retained.py一次。它逐个读取原INTENT、RETURN、CHECK、HISTORY与完整三缓冲，检查内部一致性及原资格比较记录；它不重新运行数值oracle或native，不能称第二个独立数值资格。其输出必须位于被检查qualification目录之外，且检查前后该目录逐hash不变。

## 4. 时间、进程及未知调用

原qualify子进程120秒合同保持，原run_qualification也以120秒对子进程监督，并要求实际返回wall严格小于120秒。新包装给整个run_qualification父命令150秒，包含父级校验和返回写出；这不延长原子资格120秒。原件checker命令30秒。

包装自身只有启动时一次设定的300秒monotonic截止。命令启动前必须有完整命令cap+30秒余量；不足即拒绝，不缩短后重新续期。最终RESULT写出后的一个实际monotonic样本同时决定TERMINAL状态和记录observed；随后terminal写出/print/退出尾部仍须云提供者的权威终态证明，不能从早期样本宣称最后字节在300秒内。

所有子进程继承原process group，不创建detached session。正常成功必须两个原命令实际返回0、原科学deadline/结果门、artifact-only门和全部来源守卫通过。异常、timeout或取消不自动重试，不换request、candidate或版本。

包装在调用launch helper前保守标记attempt；即使后续在helper的派发前预算门失败，该标记也不被解释为实际native执行。异常后只统计已封存且身份/缓冲匹配的RETURN下界；未成功完成整个流程时给出[confirmed,220]的保守调用区间（仍在源身份守卫内）。缺INTENT/RETURN不能证明0，也不因直接父进程退出就宣称孙进程已静止。若源身份无法再证实，区间上界为null，明确未知。成功且全220原件已检查才可记[220,220]。记录的未配对INTENT数量与未来仍可能出现调用的保守上界分列，不补造结果。

## 5. 资源与留存

选择正常HeptaRuntime Colab qiqian CPU600 profile private-ml-cpu600-as16g-art96m-v1，不改变profile、账号、已有runtime或其限额。正式plan时必须再次取得当前ready/资源事实，不能沿用此前构建时点的ready结论。

包装不提高任何RLIMIT；要求实际继承FSIZE=4MiB、CORE=0、AS不超过16GiB、CPU软/硬不超过550/560秒、NOFILE为32–64、STACK软8MiB且硬足够、单核affinity及nice≥15。记录实际Python二进制bytes/SHA、版本、平台和限额；子命令使用-I/-B。本profile是process范围，不声称硬性同时进程树内存限额。独立峰值RSS和已wait子过程CPU分开记录，不能把两个峰值相加称实际树峰值。

原qualification目录上限严格保留4096文件、单文件2MiB、逻辑总量16MiB；失败原件也接受相同检查。外层来源、工具及两层命令原件另计，不伪称科学16MiB包含全部传输成本。整体封存上限8192文件/32MiB，压缩后以8个连续原字节part输出，每片≤4MiB，满足既有FSIZE。完整包重拼SHA与逐成员bytes/SHA均保存；无抽样、删除失败或覆盖旧证据。超限导致FAIL，不能只留漂亮摘要而称完整。

声明11个真实用户artifacts：8片、ARCHIVE、RESULT、TERMINAL。normal planner自行追加输入attestation与process资源attestation这2个保留名；用户列表不重复提供。预计13个实际outputs，collect必须实际核对完整性和release回执。

若异常时仍有未知后代，封存只称稳定读到的partial原字节，不称最终完整进程历史；发生读变更会使封存门失败。保留真实FAIL和partial，并由正常collect读取实际可用产物；不自动再次运行。

## 6. 发布与解释边界

收集后另作artifact-only核查和独立根审；不得重跑220资格充当复核。新结果只支持本有限ABI/算术/拒绝/前驱链名册，不能推出普通整数映射的精确实梯度、实际整数trace几何归零、学习收益、owner安全或RSI。最终格式化单独记录差异及身份，格式后不重新科学运行。
