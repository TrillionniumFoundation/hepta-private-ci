# 固定 joint due12 执行外层

只有 immutable 源；本轮 0 H/宿主/模型/NumPy/import/编译/训练/ref 写入。Root 唯一发布和执行。旧 22 科学/数据文件和 12 个测试方法没有修改。

## 固定入口与来源

- SOURCE：/home/qian-qi/.cache/ndu-joint-due-time-causality-282018167c22-v1/execution_source_v1
- OUTPUT：同父 qualification_run_v2；AUTH：同父 AUTH_due12_v2.json。
- 32 payload 共616121 B；含 freeze/manifest 共34文件629557 B。
- 原22件467155 B、原runtime/provenance七件、原DUE_TIME_PLAN一件均不变；只新增 run_due12.py 和 EXECUTION_PLAN。
- 新入口361行，相对实际 run_actual_paths.py：9 hunks +170/−134，纯文本双向重构严格相等。复用已有 checked/put/收尾及完整原 Epoch，没有新进程 owner。
- 原20恢复ref 3d05ade59d76d805f6e1c8c389e26346ad52f5fe；fixture和测试正常ref 23bb527445aa3aec98822a33e98204f6bb5c9687。SOURCE_MAP全22路径绑定后者。
- fixture原件为 ffe807050e13924b0d97f39e776f4c97dd99cc8b，7099 B；不在36e9ddd历史同路径，不能把该历史ref当fixture来源。测试原件15370fb2badce3b486fa6664f81054d9d9982447，12142 B。
- 原runtime七件沿9d23242d21d98cac6b42c5a4b579a368c8133f4e的真实 manifest 30eea5cb4bf750f1813df08fe309a822c8f5cfae映射追到blob，不猜继承文件的normal子路径。

## 相对导入、实际计算及前置范围

joint_due_time_causality_tests → joint_task / joint_inference_package → joint_deploy。joint_task复用task_value_factorial.task的真实ContentAdapter/packet/save和digital_read_before.task的原public36特征。ContentAdapter检查UPSTREAM_FILES四条原pin，动态加载memory/reference.py，并读两个原NPZ。

PEP420五个namespace必须各只有固定SOURCE下的一个__path__，无需__init__.py/config/Rust动态库。完整22件虽含teacher/train/export源码，本次不会导入或调用这些训练/teacher路径。NumpyPolicy仅定义被导入，predict/export均0次。

所有stdlib/NumPy random、linalg、format/NPY/ZIP、cp437、unittest和固定本地模块先加载，再建立before快照；实际模块路径与固定SOURCE_MAP核同。原ContentAdapter的动态reference没有注册sys.modules，这是原producer行为；其完整源和依赖仍受原upstream门及外层source首末全SHA覆盖，不能把module库存称为包含该未注册对象。

复用的原Epoch明确要求torch.classes/torch.ops真实单例/类型/静态sentinel，所以入口导入Torch只为原runtime身份闭包；没有新增Torch测试、forward、reverse或update。唯一真实模型计算是原NumPy FullHX一条32步路径/readout。若完整旧runtime在当前宿主不满足，按原门失败，不安装、不降门。

固定解释器7477160 B/SHA52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。原RUNTIME/EPOCH_BINDINGS原UTF8不变，历史ns未经JS重写。新H先验原14critical+当前libc/libm+两alias定义源，再核完整loaded module/map/file首末。Root单独核过Python/NumPy两件不是这整个当前数值epoch。AUTH不预填外部preflight=true；固定字符串为must_complete_in_this_H_before_cases。

## 12项与失败保留

直接执行原DueTimeTests的固定12个方法，原main不调用；先核unittest实际names与原设计完全相等。每项保存not_run/started/returned/failed、时点和原错误。断言失败仍按既定次序处理后项；deadline/异常停止并保留未运行项。不重放任何case或H。

十个状态例不读隐私packet/evaluator。两个实际文件例分别验证：request-time无效packet_0不读、只在due边界读真实packet_1；缺due文件真实FileNotFoundError且保留已付费用/repair。正常setup1、read尝试2/返回1/缺失1、FullHX forward/readout各1，原packet RNG seed991801、32整数；没有policy预测/训练/反向/CTMC指数/affine golden。

partial账只用原ACTUAL中真实setup和read记录，不以expected_work冒完成。若case11的setup失败，原case12可尝试第二次setup；这是固定第二例，不是外层重试。最多两次setup、最多一次可进入fullforward的packet读取。

两个原NPZ已从23bb正常ref完整取原bytes/SHA，仅纯JS读中央目录，0解压/模型：baseline16成员264304 B，checkpoint21成员27556 B，一次setup固定NPY展开291860 B；两次setup声明总583720 B。完整37条保存在FIXED_NPZ_CENTRAL_DIRECTORY。这是固定已pin原件范围，非任意ZIP通用decoder；实际解析仍由原NumPy完成。

## 正常/失败预算与输出

保留60秒H、全程序工作start+45、最终start+55、512MiB/CPU100；OMP/OPENBLAS/MKL各1线程。当前runtime加载和全SHA首末也计入同deadline，未估计或承诺实际必能完成。

- 32payload+freeze+manifest+AUTH各两遍=70次显式whole-file读取。四业务文件各取得稳定原pin后再次严格读回=8次，正常named读合计78；原硬帽192 opens/32MiB。
- 34source=629557B；AUTH≤65536，四业务成员各≤65536；正常named预约上界2×629557+2×65536+8×65536+78=1914552B。这个数包括每个whole-file读取的EOF哨兵，不是所有Python内核read调用计数。
- generated例外仅限四个精确输出的第一次未知hash；稳定完整bytes产生pin后立即按原pin第二次严格相等。所有source/AUTH/已有runtime SHA门不变。
- 原Epoch独立总账保持2GiB/16384 calls/4100 opens/2048文件/4096模块，8个512open分片，原Reader局部1024/8192/2GiB门及每次实际read前全局预约不变。before测定集合后按原公式预核完整after预算，失败则不进入测试。
- 上述显式账不冒充拦截全部Python import、NumPy ZIP/libc内部I/O；这些完整工作由同H时间/CPU/内存承担，固定来源与实际模块/原读回执另存。

7个正常文件：cases/actual_due_member/{packet_0.json,packet_1.json,public.json}、cases/actual_missing_due/public.json、CASES.json、RESULT.json、MANIFEST.json。前四为原测试实际write/save，原业务代码不改。严格只准两个子目录/四名字；固定单成员64KiB，固定业务总256KiB，单链接普通文件，完整读回并fsync。成功要求四件齐全，失败保留真实已存在子集。

CASES≤256KiB，RESULT≤6MiB，MANIFEST和FINALIZATION_FAILED各≤64KiB。正常含业务成员最大6881280B，附加最大late错误后6946816B，均<8MiB；put预留业务256KiB+末错64KiB。正常wrapper3写/3完整读回；late错误最多另1写/readback，沿16尝试/16readback硬帽。目录fsync正常4。原无runtime测试报告1MiB不够完整epoch原件，因此这里明确复用父外层6MiB RESULT/8MiB总输出；未扩科学工作/时间/内存。

四次原write_bytes/save和原ContentAdapter/NumPy的业务读不冒登记为wrapper账；实际read receipt、固定原source域及宿主总成本分别保留。after数值快照之后再做业务文件的fsync/完整回读及结果JSON序列化，只用既有stdlib；不把此阶段冒称包含在数值before/after内部。

完整RESULT保留第一错误、每个case状态、原失败细节、setup/read前缀、完整当前Epoch、source首末和partial库存。最终result/MF/目录同步/输出后deadline任何失败都非零，尽可能追加FINALIZATION_FAILED；不能由较早RESULT.passed覆盖实际H非零。AUTH/源准入之前的错误由外部既有H完整stderr/终态保存。

## Root唯一派发步骤

1. 正常发表后按SOURCE_MAP创建34文件；原NPZ搬原bytes，不重建。不覆盖任何既有目标/链接。
2. 审完填AUTH.template的source_review_complete与实际source_publication，固定source/MF pins、路径、45/55/8MiB/无重试不改。模板false/null不声称ready。
3. 创建AUTH_due12_v2.json并算全SHA，填唯一REQUESTS，原-I -S -B -X/cwd/三线程环境保留。
4. 新H自己核当前runtime后只执行原12项；Root完整收回七输出/失败子集、stdout/stderr和H终态。没有新增训练、affine golden、Native资格或模型效果结论。

旧直接module REQUEST保持未执行历史。对恢复22文件的源码身份闭合不等于生产全模态已经接通。本包不安装runtime、不重跑任何旧科学资格。
