# 同featureV2执行准备说明

实际准备路径为 source-v2/run_once_identical_v2.py；数学核心是 source-v2/identical_feature_batch_v2.py，driver是 source-v2/qualify_identical_v2.py。旧V1 kernel与reference/qualify_online_v1.py原字保留。该包尚未执行资格。

launcher显式按同一模块名online_schur_v1加载V1，再加载扩展、原helper与driver，避免两份Observation/OnlineSchur类型。原helper的run不被调用。private module例外仅接受这四个固定源码路径及execution freeze内的完整byte pin，不放宽外部Python/native库集合。

提议ROG ROOT为 /home/qian-qi/hepta-identical-feature-batch-d01ae8c518bc-v2/execution-bundle-v1。ROOT.parent生命周期扫描只覆盖这个新任务目录，不扫描/home/qian-qi、任何旧target或其他任务。原输入仅按62个固定路径只读核验/复制。

科学上限1 CPU、45 CPU秒、60 wall秒、512MiB AS及memory、单文件4MiB/总16MiB；H外层75秒。实际入口严格Python -I -S -B -X pycache_prefix=/dev/null。没有自动重试、预算增加、样本替换或静默fallback。fresh内存/磁盘/CPU/lifecycle前检不是资源预留。

probe_runtime_v2.py仅AST/compile-only解析六个源码文件，执行launcher的标准库metadata路径与完整parse_cli，不导入四个数学/资格模块；对sys.modules作显式拒绝检查。它记录实际Python/stdlib/native maps、当前外层资源限制和source前后。运行时pin生成后，才生成EXECUTION_FREEZE及精确H请求供root审阅；当前没有科学执行授权。

资格保留原全部X/Z/y，只读取现存P15特征，不重新构造Z。这不表示Gram/求解乘法为零：它们在Meter中完整计量。新core的4087是静态预期，必须实际核验。112阶段包含初始化、参考求解、控制、验证；总事件CPU不作生产单步成本。四面另计。

正常输出计划保存14份完整1617标量数值state、14份身份、7份完整成员列表和7份W/m/q/scatter报告。32份原面系数与16份权重/正则控制面系数全留存。若失败，归档按整个输出目录枚举，不凭完成Cell列表过滤。各项预算由写入入口硬检查，超限保留真实失败。

driver中的参考输入拼接、核验方法来自原helper，已由HELPER_REUSE列明。新的结果不得称新增泛化数据、端到端训练提速、BP优势或生产采用能力；同一状态/候选身份相等只维持原已知结果。

Trial.check原字语义：每个false条件均写事件后raise AssertionError。driver保留Cell失败前缀，任何errors/缺固定Cell均整体FAIL。加载扩展后launcher显式要求extension.v1 is kernel且extension._Q is kernel.Q，helper通过同kernel参数使用它；未导入第二份V1。

输出容量的无条件上界超过当前预算，详见plan/OUTPUT_CAPACITY_AUDIT_V2.md。原16MiB仍为硬失败上限，不宣称事前已保证完整输出能装下。
