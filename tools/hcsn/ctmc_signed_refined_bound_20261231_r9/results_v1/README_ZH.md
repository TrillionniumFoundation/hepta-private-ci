# R9 联合频率细化与局部时间导数：唯一实际结果

本次固定资格完成全部预定工作，**整体 acceptance=false**。六个通道中四个的原全时间充分界通过；负漂移的两个通道各有两个时间格超门。没有改变0.02门、q、Omega、Lambda、时间网格或物理模型，也没有补跑。

## 原始身份和结果

- 科学执行 UUID：8e74fdd6-8eae-4e2d-8980-3dddb5b58ebc。
- H 原任务：1a2cd72dabe-13a23-55ce；唯一键 hcsn-ctmc-signed-refined-r9-20261231-v1。权威终态 failed/exit2，非超时，日志完整。
- 科学状态 joint_bound_rejected；没有原语异常或预算失败。wrapper 状态 scientific_gate_not_passed，确认自有子进程已回收，postflight_failures为空。
- 完整 RESULTS.json 为4,624,366B，SHA256 a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f。
- 原 ZIP 为2,833,086B，SHA256 4de56952478ca7e561efbcace946747a4b5780f872a785ef1ed41400f8c188cb。21个成员含两份完整原输入、六科学源、包装、全部新节点/进度及结果；保存读取独核各成员SHA一致。最终 WRAPPER_STATUS.json 在原ZIP完成后写入，另行保存。

原R7r2 v3与R8的执行身份、原失败和历史档案缺口均保留。本结果不是把先前执行重新标成成功。

## 六通道全时间上界

下表是原已保存的上界显示值；精确十进制端点与最坏格完整分项见 SIX_CHANNEL_DECOMPOSITION.json。每个通道检查128个闭时间格，其并为[0,6/5]。

| 漂移mu | 初态 | 最大充分界上端 | 通过格数 | 原0.02门 |
|---|---|---:|---:|---|
| -0.2 | fresh | 0.0200751983718108834 | 126/128 | 拒绝 |
| -0.2 | mixed | 0.0207343960217245036 | 126/128 | 拒绝 |
| 0 | fresh | 0.0177197493158861763 | 128/128 | 通过 |
| 0 | mixed | 0.0184232974749438834 | 128/128 | 通过 |
| +0.2 | fresh | 0.0154428587116621512 | 128/128 | 通过 |
| +0.2 | mixed | 0.0162894866123518501 | 128/128 | 通过 |

两处拒绝是当前充分上界没有达到目标，**不是已证明真实误差大于0.02**。原R8六通道均拒绝；本次只为四个通道关闭同一理想空间CTMC/固定初态的全时间充分界，整体六通道合同仍未通过。

### 负漂移的最坏格

fresh最坏格中心为9/128。原保存各费用上端约为：中心绝对值0.01753838938846、中心频率余项0.001307474771667、线性时间费0.0001693433810715、二阶时间费0.0007923391999855、中频费0.0001280591676522、高频与上出口合计0.0001395924629786。

mixed最坏格中心为9/640。相应上端约为：中心绝对值0.01054198530838、中心频率余项0.001295295487296、线性时间费0.003312438195795、二阶时间费0.002746307304054、中频费0.002673022842816、高频与上出口合计0.0001653468833865。

这些分项来自本次原件，未用后续改法回写。后续逐格指数收紧属于另一事前冻结的保存算术单位，本目录不包含其结果或预定通过承诺。

## 实际成本与资源

科学内部71.95031957898755秒；完整entrypoint72.01929137998377秒；wrapper到最终收据前72.44536204100586秒，终端打印前72.44785407601739秒。三者时钟范围不同，不相加冒充独立成本。

实际完成3个Transform上下文、233个父叶细化、466个新中心jet、59,648个子格累加、119,296次显式相位请求、384个时间格、768个通道中心、1,536个J0/J1输出。底层另计28,064,306次real_operation、2,061,118次complex_operation、127,154次transcendental、7,813,952个trig_term、118,755次constant_conversion；实际started=completed、failed=0。初始化80个pi_term、66个coefficient也计入。没有新ODE、金融oracle、Gaussian参考、轨迹或整子区间jet。

实际CPU affinity为[0]；启动器读回 SIGALRM 未阻塞，cgroup memory.max=1073741824，cpu.max=100000 100000。父soft/hard AS256/640MiB，子384/384MiB；子PDEATHSIG=9实际握手。父最大RSS39,153,664B，子59,854,848B。父子AS和不包含外部H服务；实际cgroup/外H260秒额外监督有单独原件。科学180秒、父包装240秒全部原门保持。

源码AST准备、包装AST准备、正式发现和传输预检单独保存在父目录preparation与runner/dispatch_v1。新鲜Kaggle evaluate为3.002秒、三账户401/ready=false；Colab完整输入超现行4MiB单件/8MiB总量合同，无云科学提交。没有使用URL、拆件或隐藏压缩规避计算准入。

保存归档处理 UUID ce17cb7c-4b7d-4f52-ad23-11b8825e1371，0.5972571409947705秒，0新模型/jet/超越函数；只读取、哈希、校验ZIP、比较保存有理上端并制作无损传输分片。其accepted=true只表示归档处理成功，不改变科学acceptance=false。MCP读取途中四个只读批次失败，随后仅重取同一不可变文件并核对原SHA，没有重跑科学。

## 证据导航与限制

- raw/science/RESULTS.json：完整新节点、J0/J1、全部768格费用、门与实际操作日志。
- raw/WRAPPER_STATUS.json、raw/science/EXECUTION_RECEIPT.json：实际资源、身份、时钟与回收。
- OPERATOR_START.json、OPERATOR_TERMINAL.json、OPERATOR_STDOUT.log：原H请求、权威终态与实际cgroup/信号掩码。
- R9_SIGNED_REFINED_V1.zip、ARCHIVE_INVENTORY.json：完整原包与成员SHA。
- SIX_CHANNEL_DECOMPOSITION.json：六个最坏格的精确原分项。
- ARCHIVE_PROCESSING.json、archive_saved.py、READ_MANIFEST.json、TRANSFER_RECORD.json：保存处理及字节传输身份。

通过范围仍为固定三个coarse理想CTMC中的四个既定通道、固定reset与精确物理不应期，以及原[0,6/5]时间段。它不覆盖全初态、旧F64程序全时间实现误差、移动边界、金融场瞬态、全网络训练或多模态优势。没有用固定36点成功替代全时间证明。
