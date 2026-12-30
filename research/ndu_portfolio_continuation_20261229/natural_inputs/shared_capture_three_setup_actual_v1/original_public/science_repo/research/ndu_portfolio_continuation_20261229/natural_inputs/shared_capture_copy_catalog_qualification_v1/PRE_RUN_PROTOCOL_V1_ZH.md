# Copy15 首次独立实际资格协议 V1（源码阶段）

## 1. 冻结对象、执行授权和旧结果

本包是新同 owner Copy15 catalog 的第一次资格候选。canonical namespace 为
research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_qualification_v1。
源码创建只做 UTF-8 文件、AST 与 SHA 核验；没有导入候选、建图、执行 native/Decimal/Torch、读取权重/媒体或训练。实际执行只能在 ROOT 审核完整 source/RUN/运输后由 runtime 唯一启动。旧十计划、旧实际四请求均输直接 known-image-copy+video 的结果及原失败保持不变。

核心是 shared_capture_copy_catalog_source_v1 的 87 项冻结：
d87276f48fa1cc375f5e641e1945a5219967d4f5ac4bcf20617722a80105d58a。
ROOT 完整源门 cceabfe364a6d849b49b1962a7035f25ce6357e154fdc7a8ea338f81e819bf27，
General owner 四模块独审 8beaadab9efa950ea7415dbee47c7c9558ad36a6958c73c675abb815ef86ad39。
新资格只调用冻结核心，不用伪造 table 强制 NDU 选择 copy；forced learned/absent 是独立明确的功能参考。

原 ActualInputs 的 source-generation、science_execution_authorized 是旧包历史元数据；
保持原字节、按原 validator 核验，不将它冒充本次授权。新的 qualifier source、核心执行 generation、ROOT gate、RUN 和实际数据 SHA 必须分别冻结。原 decoder-family generation 与实际新 owner execution-generation 不混写；新 wrapper 不重标签旧 bank。

## 2. 固定任务与信息边界

只用既有四请求：
davis:train:bear:w0000，
davis:validation:blackswan:w0000，
davis:test:bmx-trees:w0000，
davis:test:scooter-black:w0000。
已有数据和评价均属 development，非新的 pristine confirmation。image 是已观测 frame3 的重建/copy；video 只以 frame0–3 自回归预测 frame4–7。不是图像未来预测、四模态统一语义或 foundation 完成资格。

15 计划顺序固定 absent/learned/copy × video0..4，含三个 video0；8 个 generation 槽后另算一次 setup 的 h 逆。没有第九个 generation 槽。完整 law 保持同 capture 的四个未来损失联合，image 的 cell 均值为确定点预测；copy 已知目标损失精确为0。未知真实条件律误差仍 null。

RawGuard 只在真实 pending 整批存在且当前 request/binding/cursor 一致后允许原字节 reader 进入。复制从同一已授权 past-derived image 路径取 F32 [1,28,28]，slot1 内 initialize 一次产生3136逻辑B。不会借旧 learned encoder 付费结果免费复制；该条 copy 自己承担真实输入读取/归一化/clone/序列化、owner 与输出费用。selector 只在 paid decision pending 后读取 past 特征和 train-only bank；当前 future 不进入 policy。所有路径与 native 选择封存后才启动独立 stdlib scorer 读取 terminal targets。

## 3. 固定 case 范围及执行顺序

1. 四请求各一次真实 NDU 和一次 direct_copy_and_video，共8路径。每次 NDU 真实执行3个最多5计划的 native group；不会复用别的请求 table。直接参考用三成员 owner 和其真实费用，保留不同完整 Binding，只比较明确共同 payoff/feasibility 投影。
2. bear 两条独立 functional_learned_and_video、functional_absent_and_video，各固定 video4，合2路径。只验证原 learned 与 absent 分支、状态和费用；不计为 NDU 策略胜出或修改选择。
3. bear 一条独立、真实求解的 recovery 路径，含三个 OS 进程和两次真实 crash：A 在 slot1 的 owner.complete_batch 已提交、bridge 尚未返回时 exit77；DB slot2、local slot1。B fresh 恢复四成员 epoch+1，从 slot2 执行到 slot7，在 cleanup 已提交且 local 仍 READY 时 exit78；DB CLEANED。C 再 fresh 四成员 epoch+1，只执行 close，新增恰1 owner 操作。最后 epoch 全为2。
4. 固定20 owner拒绝、37 pure validator/parser拒绝、1 before-pending 原始reader拒绝。支持的四正常 NDU 各另核一次重复 plan 拒绝。
5. 一个真实 malformed native process 的收费失败；另一个真实 video stem 执行完成后 post-hook 故障。每个失败再核 retry 和 restore 均拒绝、owner/physical/native观察不变。

最多11条完整轨迹。若真实 cell 不支持或实际计划未选 copy，不替换请求/plan；保留 unsupported/coverage=false，最终相应门失败。直接 copy 参考仍照固定范围执行。恢复路径不因为覆盖不足改表；实际选中的 copy 才能令 copy-crash coverage=true。

每个 native call 独立原30s/1e7 work门、host45s；最多15成功+1失败=16启动。原 receipt 的 failed completed W 和 full U 必须 null，不能把未知计成0。唯一调用数量按实际 native/NN/RECEIPT.json 目录计数，不累加 stop 复制 history。

## 4. 原模型工作和资源上限

保留 Py3.12.3 / Torch2.9.1+cpu、F32、1 CPU affinity、threads1/interop1、原 checkpoint/config/seed/只读参数与 flags。逐进程 AS16GiB 与真实 aggregate cgroup2GiB 分列；本资格要求实际 cgroup limit/membership readback，不能从 AS 或 H请求推断。没有 training update。

新工作量首次冻结为内部540s、整个科学树600s、外层900s。core V1 的180/240/600只是未执行草案，保留历史；此协议明确替代本资格执行范围，不修改 core 算法。子模式内部 crash140、resume_cleanup85、resume_close55、score145s，父 host deadlines150/90/60/150均再受父 remaining 限制。时间上限不是保证所有最坏耗时之和必可完成；超时停止并保留失败，禁止加时重跑过门。

每完整 learned+video4 最多2506240 MAC/10 NN/476 events/52288B；
copy+video4 为2193408/8/448/52288B；
absent+video4 为2193408/8/448/49152B。
4实际NDU、4direct copy、2forced、1recovery的正常最大合计：
26004480 MAC /100 NN /5096 events /572032逻辑B。
post-stem故障增加729088/1/256/0；总上限26733568 MAC/101 NN/5352 events/572032逻辑B。
100和101均为上限，不冒充实测值；实际按每条被选计划与真实 hooks 汇总。
ModelPool 每个 OS 进程的加载/复制/hash、owner DB、native等待、纯Python/像素I/O与序列化耗时另外记录，不抹除为“copy免费”。Dense-MAC不是全部CPU指令成本。

所有神经根入口均由实际 pre-hook 读取整批 pending ticket、4或3成员 frontier、used_operations和4轴余额。每成功轨迹 hooks=owner声明费用、root条数=NN数、完整output字节=outbox logicalbytes。模型 post-hook失败允许模型状态未提交，但实际已完成stem和预留费用仍保留。owner拒绝夹具另有6个已收费操作/1 MAC预留、没有实际NN，不混作模型执行。

## 5. 同 owner 费用与输出交付

NDU 的四成员 controller/image/video/decision 支持所有15计划，成员及binding不因选copy重注册。setup真实1操作，planning另2，固定费用为1e6+3*1e5+真实成功W。每槽一次controller+实际模型动作，cleanup/close恰按实际成员terminal状态收费。
learned→copy 同 video k、同已付 setup 的 generation rate差固定
[3924640,1583680,0,0,0,0,0,0]。
最后一槽没有旧外部三成员 copy 基线的100000差。该差只发生于另一个独立执行器的实际decision cleanup费用，不能借来作同owner支配证明。

copy slot1通过与learned同接收端 committed_emission，连续读取两次相等且storage不alias，Tensor typed digest等输入F32；不新增NN/owner扣账。终态先按原 Emissions 格式导出所有输出，再对每份outbox真实 acknowledge 两次（True/False），读取已ack结果emission=None，serialized retained bytes精确减少、snapshot bytes不变，余额/NN不变。local-consumer ack不等于外部delivery确认，external_delivery_acknowledged=false。

direct参考三成员固定setup1.1e6，无native W；原same-capture payoff、预算、输出时间一致，完整support/model执行binding不同且保留。比较完整setup后的真实费用净值，不声称扩充catalog本身必覆盖额外规划费。

## 6. 双次 crash/fresh 恢复

A边界先 fsync 已提交owner快照、batch、真实meter/raw/native/W、参数/flags/RNG摘要，再 os._exit77，不要求 crash 子有正常SOURCE_AFTER/ENTRY终态。B只获原metadata/9 modelassets、当前同owner DB、已存plan；本profile明确四成员，不使用旧四模态五成员假设。B没有 raw/future/train-bank/native ELF；实际 RestoreInputs 验证文件白名单，任何raw调用增加计数并拒绝。B必须从同已提交plan继续，不重编码已初始化状态、不再求解。
B cleanup commit后 fsync exit78，四状态/epoch与累计physical皆来自真实owner。C仅再fence全部四成员并close，0raw/0native/0NN、owner+1。两个恢复各自核先前owner run/余额、revision/state/status/binding保持，仅epoch+1。

普通bear与恢复路径比较输出逐字SHA、选定计划/law/各plan区间/实际W/setup/generation rates、物理cost、final余额和操作数。epoch和管理历史单列，不声称原始controller字节相同。初始化/恢复读取checkpoint的host成本仍记录，0modelcalls仅指神经kernel。
模型/RNG/flags检查为各OS进程真实前后比较；私有DB和真实Tensor不公开。

## 7. 独立数学与 terminal scorer

所有真实 choices、输出、前缀、native INPUT/OUTPUT/RECEIPT/VALIDATION 以及失败证据先 SELECTION_SEAL fsync，再进行 independent Decimal。原独立 qualification_reference.py 逐字复用，固定100digits、每根280次二分、残差<=1e-70、比较slack1e-60；不是外向舍入形式化证明，也不回馈policy。

每个成功NDU路径：
3组全STATE/ACTION/实际selected-policy独立参考，每组76根；
15计划 quantized/unquantized 各8 backup，总240根；
合468。最多5路径=2340根。
实际11路径的 estimated和single-capture ex-post各8generation+1setup，共18根/路径、最多198。
总上限2538根，后验工作与在线setup计价分列，不自引用W。
每个k含0都验证完整terminal floor与独立fees、native区间、全catalog选择误差；原 floor量化差门和1e-8声明界不调。
copy已知image损失用0，absent用1；当前video每prefix与原34capture full collector的对应输出SHA相同。learned image与旧输出比对；copy是明确另一个函数，不误要求等于learned。

scorer是独立无Torch/NumPy进程；只在完整seal后读当前target，按原float32 normalizer算真实MSE。四主请求仅NDU对direct_copy_and_video作净值比较，forced两条不进入最优/优势统计。estimated有限bank值与single-capture ex-post分开，true条件误差/置信界仍unknown/null。负差、任何selected absent/learned、失败和缺覆盖全部保留。

## 8. 拒绝、失败与出版

固定20 owner拒绝沿原V2深快照检查；37 pure案逐条私有持久变异，再校拒绝和真实owner/meter/native/RNG/参数前后相同。它们无新求根/模型；不以硬写0代替实际观察。首次native/模型故障保留未知W/U与已付费用，retry无新增执行；不免费restore failed/pending。

每路径先保存REGISTERED/SETUP/PLANNED/SLOT/owner/observations，再验证。失败保存有界原异常、已发生meter/raw/native/owner/partial结果，cleanup/log失败只附secondary，不盖primary。子进程真实exit77/78是预声明边界；其他失败不改标为成功。外层独立subreaper必须确认ECHILD后才hash/归档；源码门不等于已完成这些实测。

公开白名单为科学source、冻结/协议/来源身份、有限数值/选择/成本/receiver与ack摘要、原stdout/stderr、资源和安全route原件；所有loss及不利比较保留。私有包括EMISSIONS.f32、原输入/weights/native ELF、fresh modelassets、owner SQLite/其sidecars、完整变异对象。不得将input/输出像素、Tensor/DB/租约key/token写入Git。无模型/科学运行前不会生成actual成功结果。每逻辑源提交新增手写<500行；机械继承原件注明来源。
