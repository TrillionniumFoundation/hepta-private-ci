# 四臂全局 NDU 训练运输固定协议 V2

此目录只提供可审的运行包装源码。它不授权科学执行，不导入训练模块，不准备新数据，也不重跑已完成资格。最终 source.py/PACKET/RUN 只有在最终科学源、单一运行环境、当前正式路由和根审证据均可逐字绑定时才能构建；实际运行仅由 runtime_compute 执行一次。

## 1. 不变的科学任务

原十四输入来自固定 development64 准备，3,248,049 B；INPUT_MANIFEST.json 为90,792 B，SHA c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b。保留全部原像素/PCM、有效长度、step100权重与config，包装只按SHA复制。四臂为 original_mean、original_ndu、context_mean、context_ndu。完整128原子是外生任务混合，不能转述为共同语义多模态收益。

科学停止、参数更新、原始基线、每次试探和全部不利质量结果由 frozen qualify_training.py 决定。包装不改变数据顺序、种子、β、六轮/六试探、梯度定义、根精度、停止门或评价选择。最终科学源位置、数量和SHA由显式 pre-execution bindings 提供，不沿用过期的候选。

## 2. 独立进程与时间边界

薄入口只解包公开代码与身份元数据，并启动独立OS driver。driver固定一颗实际affinity CPU、逐进程AS16 GiB；独立child内核对Python patch和CPU Torch，再由科学入口设置threads1/interop1。科学主活动450s，整个科学树540s，外任务600s。最终execution_route必须显式冻结为rog或colab_private_cpu600。仅rog记录requested_H_memory_max_bytes=2GiB；cloud该字段为null，不虚构H请求。两路均记录实际cgroup观察，不能把请求或AS当作持续整树内存证明。

原ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403 supervisor逐字保留于source_history。新training_supervisor_540.py只把两个240字面量改成540：配置最大值及错误说明；其收养子孙、SIGKILL清理、waitpid ECHILD与失败语义不改，精确patch随包。driver等待548s，异常后有限7s/2s清理并记录原异常与清理异常。没有完成树静止回执时拒绝日志/hash/归档读取。

所有归档在该静止门之后。原stdout/stderr、普通异常、超时结果和部分文件不触发第二次科学执行。模型入口被包装尝试的次数、真实科学计数和未知失败工作分别记录，缺失报告不能补成零次计算。

## 3. 环境选择与最终绑定

只接受明确冻结的2.9.1+cpu或2.14.1+cpu、cuda=None和精确Python patch。2.14需要已实际通过的独立迁移资格；旧2.9只读环境可按当前路由作为后备。正式profile不匹配时由operator保留实际原因，不能在科学失败后临时换版本重跑。

BUILD_BUNDLE.py要求两个外部SHA：本目录transport freeze和PRE_EXECUTION_BINDINGS文件。后者严格列source freeze/locations及其文件数、单一环境、显式execution_route、仅ROG非空的解释器、当前request ID、新bundle/actual目录及先决回执身份。builder验证先决文件原字节但只把名称/路径/SHA/bytes写入公开包，不嵌原始回执内容或任何lease key。字节核验不代替根审，也不创建运行授权。

## 4. 公开与私有边界

成功所需平面公开JSON为29件：九个基础结果文件、四个ARM结果、十六个initial/final×validation/test结果；有界EVENTS.000–015.jsonl另列。可出现FAILURE.json与隔离child cwd的TRAINING_BOOTSTRAP_FAILURE.json。公开源、资源、wrapper回执和四个精确日志文件也随公开归档。其它名称不能仅凭扩展名判为公开。

正常28个私有PT：CURRENT四件、GRADIENT_POINT四件、GRADIENT四件、FINAL十六件。全部对应.pending、未列普通失败残件、原十四输入进入私有归档。原有效文件不被包装覆盖；不反序列化任何PT。未知文件保私有并使完整正常门失败，不偷偷丢弃。

正常Tensor逻辑内容合计58,354,208 B，拆分为CURRENT12,824,064、GRADIENT_POINT12,824,064、GRADIENT12,697,120、final predictions20,008,960。实际Torch序列化头、元数据、失败.pending与ZIP开销另计，不能拿逻辑量当实际归档大小。

## 5. 固定合法ZIP volumes与容量

正式成功收集要求预声明regular files存在。因此固定输出4公共volume ZIP、24私有volume ZIP及training_artifact_manifest.json，共29用户件；两个平台reserved自动另加，总31。每个使用中的volume仅含ZIP_STORED的fragment.bin，最多4MiB−4096原字节，剩余空间用于ZIP头/目录。没有对应片的volume为合法22字节空ZIP，manifest明确used=false；它不是空Tensor、空样本或科学成功证据。

先生成两个完整原始ZIP：training_public_results.zip与training_private_results.zip。逐成员SHA、原件身份、CRC、分片外层ZIP身份及有序重组原ZIP的SHA/bytes都核验，原完整ZIP持续保留。4公共/24私有volume容量不足、用户实际总量含manifest和空容器超过88MiB、任一文件超过4MiB、或任何校验失败，均报告交付失败，原件/残件不删；不另开任务绕过限制。成功门不预设压缩率。

平台reserved的实际字节在本wrapper内未被观察，按每件4MiB保守预留两件，共8MiB。用户总上限88MiB，平台inclusive上限96MiB；manifest分别记录actual_user_delivery_bytes、reserved_provider_maximum_bytes=8MiB和total_with_reserved_upper_bound_bytes。后者是用户实际字节加平台预留的上界，不是平台实际输出总量。builder/RUN也明确这两级容量，不能以零reserved尺寸假称通过。

RECOVER_VOLUMES.py只重组原归档文件字节，不解其成员、不载入Tensor；公共或私有组必须显式选择，并验证实际manifest外部SHA、volume顺序/类型/范围和完整重组身份。恢复身份绑定delivery.original和original_archive_identities，而非只依赖成功归档才写入的bytes/sha字段。archive_complete=false但已形成并分卷的失败原件也能按原SHA恢复；此时明确producer_archive_complete=false，不称它是有效或完整ZIP。发布者仍须按公开白名单读取重组后的公共ZIP，私有ZIP保持私有。

## 6. 结果门与可复核输出

RESULT的科学passed、execution_complete、各臂更新数、共同β=.1的留出变化、每模态误差以及所有基线完整保留。运输分别报告源/输入不变、实际资源、一次入口、整树静止、计量上限、正常完整文件集和交付容量。科学失败时仍收取已存在原件；运输有效不能覆盖科学failed或质量下降。

实际工作至多3328个B8预测、384模型backward、207根、28隐式backward、16560二分迭代、24接受更新；forward MAC上限17114333184、events2449408、输出Tensor字节519700480。允许提前停止导致更少工作，未知失败内核量不推断为零。forward MAC不是总CPU或反传成本，归档/复制/压缩和空运输容器均单独实际测量。

当前仅SOURCE ONLY；无模型、根、反传、参数更新、provider分配或科学重试。

## 7. 源码修订与历史

原V1全目录和source freeze保持原字节，V2只修容量、路由请求记录及失败归档字节恢复。科学33源、14数据、资源时间预算、监督器540修订、阈值和所有训练算法均不变。精确REVISION_V2.patch与原V1身份索引随新候选保留；本阶段仍不运行包装器、模型或试验。
