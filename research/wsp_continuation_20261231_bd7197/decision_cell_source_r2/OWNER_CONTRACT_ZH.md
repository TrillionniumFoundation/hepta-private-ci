# 决策域单次执行控制

本目录有可执行metadata/science入口，但尚无科学许可。四个新数学模块、六个原输入/域模块和两个包入口逐字继承core tree06343dc99e8e31d71ea81d643cc7a58bb8f3b28c；原379约束、旧48词、母锚预算4和三种LP不变。旧core原字保存在该不可变树。

## 生命周期

Root渲染ROOT_INPUT_CONFIG.template.json后，root_outer.py metadata CONFIG FREEZE_SHA创建metadata_outer_once，只启动一次run_once.py metadata。子进程不导入source包，只核源码、748086B原ZIP及运行库。Root另行确认工具外层exit0与metadata RESULT/runtime/outer OBSERVATION身份，审定源码后写ROOT_ADMISSION.json；模板许可均为false。

science在目标导入前绑定实际metadata、同一配置和源冻结。actual_once/science_outer_once必须不存在；不覆盖、不续跑、不自动重试。父以WNOWAIT保留PID，先killpg，再waitpid并登记reaped；Popen登记和waitpid登记均屏蔽ALRM/XCPU/TERM，子进程安装处理器与限额后解除相同继承屏蔽。首个退出观察必须在父窗口60秒内；清理等待最多2秒，Root还须提供64秒真实外层边界。CPython alarm只是信号触发，不称独立OS全流程硬墙钟。

## 资源

一核。父AS软64MiB/初始硬512MiB用于继承，登记child后硬降64MiB；child将继承软限提高至448MiB并硬降448MiB。父fork前process CPU<1秒，创建后CPU软/硬1/2秒，child38/40秒；成功另要求父子累计CPU<=40秒。Linux RLIMIT调度粒度不称微秒精确界。

child在控制模块加载后计work50秒，52秒alarm直接退出，逐LP12秒/逐checker3秒/搭域5秒不增加。源码核验、解析、搭域、3次LP、最多3次检查、精确序列化、持久读回及后核都收费；metadata费用另留。计数不宣称穷尽每个Python整数操作。

## 持久化

每个事件先预留字节，再全写/fsync/读回；最多512事件，日志按512KiB分片，只有完整持久行计durable。部分写入使journal poisoned，不重入或重试close，保全实际前缀。前缀预留12MiB，控制收尾另留空间；四输出目录最终合计<=16MiB/128文件，单文件<=4MiB，最终stdout/stderr各<=1MiB。

AFTER及diff先保存再比较源/输入/runtime。__main__、owner_common及source.*从runtime集合排除，但由完整源冻结和实际加载路径另核；入口__file__也在前后源清单内。原ZIP CP437等惰性编码模块在metadata前预载，未运行目标。

最终manifest只排除自身；父核所有成员及最终OBSERVATION大小后才给成功意向，Root真实外层退出仍必需。原始目录是主要证据，不自动ZIP或Library上传。normal collector必须收完整四目录和外部终态；硬停/finalization失败只能称保存实际存在前缀，不能称完整归档。内部RESULT/TERMINAL不能替代真实退出。

## 四层量词

有理连续可行、F32可存储、实际binary64分类、完整轨迹NDU互不等同。此包只处理第一层和未资格的舍入内/外条件模型；不物化F32、不C.score、不NDU。LP未完成但正裕量点通过独立全行检查时，只能报告该有理可行事实。外层exit0只表示有界过程及字节后核完成；all_three_exact_optima_verified另列，INCOMPLETE不转为无解。

原bounded_io的历史lexical计数名称不改，新construction_counts.existing_TRAIN_labels_used=384明确本任务使用354标签核固定正确数、30标签建真值约束；latent path仅词法解析不用。原64暴露流不在输入。

## r2：最终收尾退出门

保留 ec036e720f2d52499739058aa8e18157763483c2 原版。r2只修 root_outer.py 收尾：OBSERVATION 明示为自身写入、全树读回和最后 fsync 之前的记录；上述动作完成后重新读取 signal 及父子累计CPU，任一signal或CPU>40秒使真实退出非零。stdout明示final_gate_after_fsync；stdout之后再核一次signal/CPU，以免该短输出中的超限仍沿用旧success。旧OBSERVATION不覆写，外部真实退出仍是最终成功门。数学/输入12源、owner_common、run_once、资源与目标均原字；不新增目标执行。
