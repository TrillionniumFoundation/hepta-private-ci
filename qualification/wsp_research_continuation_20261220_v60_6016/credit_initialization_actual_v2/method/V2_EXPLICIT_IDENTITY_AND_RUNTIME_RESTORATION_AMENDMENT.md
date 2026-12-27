# Credit-g 初始化消融：V2 明确身份与依赖恢复后的新请求

状态：SOURCE_ONLY。此修订不执行映射资格、训练、forward、BCE、AUC、随机初始化或数据统计。根节点完整审阅后才可唯一派发 V2。V1 的失败、完整输出和成本保持原样；已经完成的依赖恢复事务不再执行。

## 一、为什么存在 V2

V1 子进程已真实启动并以 exit 2 结束。其完整 ENTRY/PROCESS 和 12 个原始文件表明，失败发生于 runtime_before_import 的原3004文件校验：“missing absolute runtime image”。mapping_qualification_call_intent、mapping_qualification_returned、case_body_intent、case_body_returned 全为 false。源的顺序同时绑定；因此只说明该次没有进入映射资格或真实训练，不把整个进程成本说成零。

原依赖清单的2252项仍逐字存在，752项缺失，没有已存在但不同的文件。根节点随后单独准入并执行原字恢复事务：749个原固定wheel成员和3个原已安装dist-info文件，共149681936 B，以O_EXCL逐件恢复；完整1506行原journal记录752对intent/complete，末尾重新验证原3004项。原运行时SHA清单没有修改，无pip、目标import或科学调用。恢复事务CPU 4.240957279秒、wall 6.325025441001344秒，属于准备成本。

V2 是根节点在恢复完成后主动审阅的新请求，不是封套自动重试，不覆盖V1，不以新结果改写V1状态。

## 二、身份变更与算法不变

父与子均使用新科学key：

wsp601614-corewsp-credit-initialization-paired-20261221-v2

新准备根、执行根、entry的KEYS、provenance_binding的KEY及协议保持一致。原V1失败材料和恢复事务在新输入中仍保留其原key；不能全局替换原收据中的身份。schema字段的v1表示未变的数据格式，不代表新请求使用旧key。

九个科学源中，仅provenance_binding.py的一个KEY字符串从V1改为V2；其余八个科学源逐字相同。entry.py也只有KEYS中的同一身份字面量变化。静态检查将新文本逆换这个字面量后与原文件全字比较，并对AST结构进行相等检查。全部原65数据/来源输入和四个官方模块逐字相同。原V1 entry、parent、binder、协议和方法另存，完整diff公开可审。

父封套仅增加一次启动前的原失败及恢复证据绑定、其保存收据和终态字段，并改用新KEYS。所有原父函数除main外逐AST相同；main保留原Popen、wait4、资源、关闭、封包和完整性门。新绑定函数仅读固定原JSON/ZIP/journal字节，不执行恢复程序、不导入科学库。

## 三、启动前绑定

新父进程在唯一Popen之前核对：

1. 原V1 PROCESS确认为真实exit2、完整wait4、collection_complete，且科学未完成；ENTRY的两个数值阶段intent均为false，唯一错误为原runtime_before_import缺失文件。
2. 原完整失败ZIP的12件及manifest全部SHA，原ENTRY和失败RESULT与其中相应成员相同；原V1源和协议另以完整SHA绑定。
3. 原恢复RESULT的key/old_failed_key、success、全部精确计数和0 import/pip/science字段；原恢复source、protocol、source-map及失败原件关系保持一致。
4. 原1506行journal与752个source-map目标逐项ordinal/path/bytes/SHA相同；原3004 runtime manifest仍是同一份。
5. 所有新准备原件的完整输入针。新entry仍执行原before-import全3004项检查，恢复旧回执不代替当前字节检查。

任何失败都会按原父封套保留已有前缀，禁止自行重复派发。旧V1父/子rusage、entry CPU/wall和恢复CPU/wall随新父的PRIOR_ATTEMPT_AND_RESTORATION.json记录；不同计时边界不相加冒充单一硬预算。

## 四、科学问题和计数完全保持

固定已曝光Credit-g development 667行、原五fold、43→1 ReLU→1的46参数结构。W_init来自五个已完成current-pre统计构建模型，转换到原保存训练内标准化坐标；R_init_0使用原固定seed index0，不选择先前AUC最优seed。两臂均从零Adam moments开始，固定1000步full-batch BCE，lr、beta、epsilon及最终iterate不变。

同一请求先完成原字面映射资格：1次坐标映射、1次标准化应用、2次内部forward、172标准化词/46参数词/8logit词核对；没有BCE、梯度、RNG、build。失败则不消费真实数组。原独立13参数资格只绑定，不重跑。

真实阶段保持10fit、10000Adam更新、10010 BCE、10000 backward、460000标量参数更新、12 AUC、10最终模型。原φ/标准化应用、mapping验证、内部与官方forward的细账均逐字段继承V1协议。run_build、标准化fit、新统计程序、超参搜索、新seed选择均为0。W全部五fold及pooled AUC/OOF保全顺序不变。

这仍是固定程序产物初始化与预注册随机初始化的有限补充对照，不能推出相对最佳训练的优势；此前统计程序构造和Agent生成成本不归零。旧历史逐字预处理失败不被本实验重分类。

## 五、原预算、环境和留存

child CPU45/46秒、wall60秒、AS1GiB、单CPU、nice15；entry cooperative CPU43/wall58秒；每逻辑臂共享加各自阶段上限20CPU秒。父在Popen前soft8/hard49以允许子进程降到45/46，Popen后自身8/10；父wall90秒。父+子不是同一个aggregate RLIMIT，完整wait4与父rusage分开报告。

仍为原Python/NumPy/Pandas/SciPy/PyArrow/threadpoolctl字节清单和已声明libc缓存整合作用域；原threadpool_info、实际线程数、rounding及运行时门不放松。-I意味着环境PYTHONHASHSEED=0不保证实际hash seed；PCG64独立种子合同不变。

子证据单件1MiB、总3MiB、256对象；父原始前缀3538944 B、至多280对象、完整ZIP4MiB。增加的父绑定摘要仅少量控制证据，未调整任何既有上限。若超限，保留失败；不静默扩容。执行输出仍在workspace持久目录，根节点发真实终态后立即全raw/ZIP/PROCESS入Library，之后才做只读指标整理。

## 六、已发生与尚未发生

已发生：V1一次真实失败；原依赖一次明确恢复成功。两者原始身份和成本独立保全。

尚未发生：V2父/子启动、映射资格、10fit训练及12 AUC。准备脚本仅执行字节复制、JSON元数据构建、diff和AST解析，没有调用任何目标模块。V2唯一请求由根节点审阅后执行；当前不能填入科学成功或质量指标。

