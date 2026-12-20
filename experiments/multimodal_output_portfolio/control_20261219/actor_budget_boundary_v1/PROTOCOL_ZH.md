# 当前接受模型的有限后继预算边界训练 V1

状态：静态协议与实现，尚未执行提案、Torch forward、候选选择或媒体生成。执行前必须由 ROOT 固定 Git 提交，并逐文件核同实际启动源。`--frozen-commit` 是记录字段，程序不会把传入的 SHA 当作自动验证。

## 1. 本轮增量

已有 `policy_coordinate_inner_v1` 在旧模型上完成过 920 个共享 F32 单坐标候选与 66,600 次 actor 调用，不能把它说成不存在。它使用固定步长，获选方向实际是 STOP 偏置；旧严格四模态内容门 B 未通过。当前原始接受模型已经推进到 checkpoint `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`、functional `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1`。

本轮只针对当前模型的五个后继预算特征系数 `policy_w[:,17]`，flatten 坐标为 17、39、61、83、105。每个候选只相对当前原权重替换其中一个 F32 字；其余 827,122 个参数字保持原样。根的特征为0，后继为1/2。理想代数提示根不变，程序仍逐候选核对所有根的实际概率字与整数计数，出现不一致即失败。

改进点是：用有限配额事件生成候选；从当前真实接受模型起步，同时执行原32项条件质量底线与新law的CE门；选择后重新执行完整模型与真实媒体codec，验收缓存再加权是否与完整新forward一致。这一轮冻结generator与foundation encoder，不宣称进行了它们的梯度更新，也不临时增加读取持久记忆c的actor结构。

## 2. 数据与身份

`INPUT_CONTRACT.json` 固定212个资产、合计29,678,175 bytes。来源是研究Git `38a12d6bd2631c18ff9316236b129301fe766b10` 及已完整恢复的两个原始ZIP；每项含字节数、SHA256和原始成员或Git blob。训练、开发资产放在不同路径。

当前checkpoint、当前8棵训练完整树及payload、原底线8棵参考训练树来自 `originals_59_failed_prefix.zip`。原失败任务仍为失败，不改写历史。接受决定、原底线、当前8棵开发树和原inference源码来自 `originals_44_recovery.zip`。接受权重是完整3,308,492-byte F32LE文件，不能用摘要替代全部字节。

底线继续来自checkpoint `95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2`、functional `6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664`。程序用参考完整73叶law核对8×4个精确等式，不把当前均值重新设成κ，不加入容差。

完整模型复验需要的144个bank文件已全部在固定Git的 `epic16_encode_e11_actual_v1/originals/` 中定位：每上下文一个4×768 F32 embedding、四份输入和四份目标媒体。固定bank manifest SHA256是 `909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c`。这是既有16上下文的精确恢复，没有新数据、重采样或新encoder forward。开发集曾多次观察，且含已记录的文本重合，不称独立最终测试。

准备器只复制和验证固定资产，绝不import或执行模型；失败目录不得覆盖或冒充完整资产。运行器逐读核对资产，bank复验沿用原始 `load_bank` 的 input/target、损坏规则、embedding与encoder-output字节绑定，最后复读输入。身份核同不等于独立认证远端历史任务或原视频来源。

## 3. 有限提案族

对64个训练后继节点、5个动作，按上下文、节点1..8、动作0..4的固定顺序构造代理。原F32概率字转成精确有理数后归一化：`p_j=s`，其他 `p_i=(1-s)α_i`。枚举全部 `11p_i` 的整数交点和全部两项配额差的整数交点，至多260个孤立事件、261个开放区间。

以保存的实际Hamilton count为基线，分别找左、右最近的不同count开放区间，各取精确中点。恒等余数tie保留动作索引规则；当前恰在事件点也按原索引得到单点基线，不假定严格余数间隙。独审指出某些单点count可不同于两侧；本族只提开放区间中点，没有枚举所有单点count。

每个中点用原实际F32 preactivation/logit作逆softmax/tanh数值映射，取最近F32字及下一个、上一个相邻F32字，顺序固定为nearest、lower、upper。每节点/动作/左右方向保留三个名义槽，恰好1,920槽。无不同区间、不可逆、超盒、重复参数全部留记录；不能扩大步长、邻域或预算追逐收益。相同完整115-word policy只执行一次，所有重复来源仍记录。

逆映射受libm、F32线性算术、tanh与softmax舍入影响；实际其他动作概率比值也未必保持不变。因此这只是确定性有限提案。没有实际F32 cell全覆盖、共享参数全域最优或必有改善的声明。证明和遗漏条件见独立 `BOUNDARY_REVIEW_ZH.md`。

## 4. 实际选择与验收顺序

1. 核验完整当前checkpoint和原loader round trip；只加载训练资产，核对原32floor等式与当前floor可行性。
2. 复用固定旧 `Policy`、`replay`、`CachedIntervals` 和严格区间工具。AST核对旧 `Policy.policy/linear` 与实际 `NeuralMedia` 方法一致。全部72训练节点的基线F32概率、归一化有理数及count必须逐字重现，原CE输入及区间必须一致。
3. 为64后继节点另做一次activation/logit probe，保存F32字。这些是额外调用，不伪称早已在旧树中。
4. 每个新的合法参数候选实际重放全部72训练节点，重建全部584叶整数质量。用固定payload质量评价同一个候选law的32条件均值与CE。沿用原区间门 `new.lower-old.upper > 2^-32`，保证未量化CE严格改善；每条均值须不低于原κ，没有用旧law评价新候选。
5. 按固定顺序只在32floor全通过且严格超过当前训练incumbent时替换，区间重叠则保留incumbent。最终对原当前模型直接复核改善，再重放获选policy。实际参数在 `[-4,4]`，精确平方距离不超过64。
6. 完整 `selection.json` 写入、flush、fsync后，才打开开发树、payload和评分。保存原与获选actor的开发观察；开发结果不改变选择或提交规则。
7. 有非空获选编辑时，从完整新checkpoint加载实际 `NeuralMedia`，沿原 `build_tree_text_memory` 对训练与开发各8个输入包重新生成。保存全部1,216个真实UTF8/PNG/WAV/AVI payload occurrence、16棵完整树与严格CE参考。比较新forward与预测的全部树字段、概率字、count、状态、head digest、payload字节digest、反馈、质量、费用和区间；只忽略输出bundle路径名。
8. 训练重新生成的CE∧32floor再次通过，开发完整forward与预先选定law一致，参数/RNG不变，输入与源复读通过，才写 `retained_checkpoint.f32le` 并记 `COMMIT`。没有可行改善则 `HOLD`，保留原模型；无非空编辑时不追加无必要的完整媒体重跑。

任何异常、资源终止或不完整输出均不接受部分最佳候选。`selected_unaccepted.f32le` 只是提案。科学接受要求正常退出0、`RESULT.complete=true`、完整manifest和retained身份通过外层接收；失败日志和partial ledger原样保留。旧严格uniform B仍为false：冻结generator的固定μ内容没有改变。

## 5. 资源与启动

需要Python3.12.3、原Python可执行文件SHA256 `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`、Torch `2.14.1+cpu` 与标准库。原codec不依赖ffmpeg、Pillow或新模型下载。本地工作环境没有Torch。desktop venv `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python` 已由正常只读任务 `1a290e88efc-774e-a571` 实测：Python3.12.3、Torch2.14.1+cpu及Python文件SHA均吻合，2GiB/一个CPU的实际cgroup通过，正常退出0。证据是 `../runtime_observations/desktop_torch_readiness/RESULT.json` 与 `PROCESS_RECEIPT.json`。该probe的model_forwards与training_steps均为0，不能当作新模型复放或训练结果。probe看到intra-op=1、interop=24；本runner在科学启动前显式设置两者为1，实际读回断言并保存字段，资格检查仍会在实际运行时重新执行。

外层用正常CPU process入口，以2GiB memory cgroup、至多一个CPU quota、固定960秒进程硬截止启动。程序核对实际cgroup，固定单核affinity、Torch线程1、nice15，并设CPU840/841秒、单文件4MiB。工作wall840秒、结果发布截止900秒、输出64MiB，其中512KiB留给失败与manifest。没有GPU任务；本次小规模CPU actor/媒体复验不替代持续研究。

最多138,528次缓存节点真实actor重放，另64次activation/softmax probe。有获选编辑时完整forward另有144次actor、16次initial、128次advance、1,216次head/codec；bank input/target解码另计128次。候选数、完整树数、已完成槽均留日志；不因结果不理想自动续跑、增预算或覆盖旧输出。

准备和运行分开。冻结后ROOT核同全部实际源，先用 `prepare_assets.py --repo <固定对象仓库> --original-zips <两包目录> --output <新资产目录>` 复制原件。另一宿主也可按完全相同212项字节身份构造资产，运行器不会放宽身份。再用合格Python执行 `run_boundary.py --assets <新资产目录> --output <独立新输出目录> --frozen-commit <冻结SHA>`。本静态协议未启动这些命令。
