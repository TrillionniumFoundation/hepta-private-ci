# 原379约束的宽位整数原生源码包

本包直接解码原F32权重与F64特征、margin、RMS字，在2432位整数中验证原379条约束。源已实现；作者调用、Core生成、参考计算、实际输入解码、SDK编译、VM和native均未执行。

## 已实现

source/author_guard379.js派生原9整数helper并定义11个新函数，业务入口一次处理完整字段，不生成候选或评分。reference_original379.py提供不同计算路径的完整精确输出参考。packet_original379.py重建全部379条名称/origin/constant/12系数，重算原父old_cost、cost、Hessian、a0并逐项对回原domain。extract_original_basis.py复用原Stage A适配器，复制q原字，沿原JSON→F64路径提取old特征/RMS/margin；没有新样本或filter。generate_core_once.mjs沿Guard48已用生成控制源派生，固定新root/源码/Node/实际cgroup及Root许可；生成物仍须再次独审。

current固定候选的旧48字，原parent固定预算原点，两者可有不同旧块。原父不同正例current/candidate old列0为[-1,+1]而parent为0，成本2而非0，全部保护与预算通过。新核不重复finite162旧版的多余parent相等门。

TINY完整保留为196*(2^53-99)*2^149。共同格2^-1223覆盖有限F64×F32；原特征范围下保护比较中间量<2^2302，完整原父成本<2^2383，38个u64 limb足够。这是解析类型域证明，不是已做实际私有数组扫描。

SOURCE_BINDINGS列Git原件；INPUT_REQUIREMENTS列保存Stage A、domain、current、parent。最多两候选由Root另行预声明完整原字，本包不挑选。原379与22-relax新臂、任意有理行、其他budget、完整NDU、生产应用严格分开。

## 下一步及成本

先审完整源码，然后只授权一次生成，独立核新Core的类型/CFG与逐9helper派生。21个构造性边界例目前只有固定手写计划：18整字段、3helper溢出。其同artifact两角色计划为42VM+42native、2compiler；之后实际两字段另计4VM+4native、2compiler。没有物化夹具或运行参考。

生成控制继承10s工作、8s作者触发、Node128MiB堆、实际一CPU/256MiB/nice15；Root20s外限/CPU15,16模板未填实际身份。SDK预算明确未准入：每字段保守10970457个列明循环体，不是动态Core指令数或实测耗时。必须先审完整workload的artifact上限、VM燃料和native限额，不得默增profile、略过baseline VM或删减379行。

## 返回与保管

返回0且completed表示完整计算，math_pass仍可为0。不支持/溢出/trap/ABI非零/外部未知须整块discard。独立数学失败前缀不作成功oracle，但实际SDK完整VM/native一致性不可豁免。新owner须沿Guard48 R2保存两VM全返回，再用固定_value_observation生成prepared，再保存/核两native全返回。

只有实际读回的buffer才可称native字节；保存hash或value对象不能替代。仅写新输出，不写参数/checkpoint。缓存必须绑定candidate/current/原parent/RMS/全部原行/domain/Core/环境/合同原字；事务接入仍需原typed head、CAS、stage/inverse、AlwaysRestore。本包没有lease/adopt。

原gamma99/TINY对实际消费者的前提仍须原后端合同支持；新整数核不推出NumPy/Torch、ACT、金融或NDU结论。对于已保存连续KKT与新可行F32字段，可另用同一原目标有理J*和J_selected给固定12/379格的次优差上界，但本包没有重算目标或声称字段全局最优。

当前证据只有源字节与语法元数据。所有实际输入、生成、编译、VM/native及owner采用门均保持false。旧Guard48资格与finite162失败、原源审更正分别保留。
