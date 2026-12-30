# 三成员 setup 内付费决策：首次固定资格协议 V1

状态：SOURCE_ONLY。本文与源码封存不授予执行权。ROOT 完整源审、真实输入与运输末审后，唯一执行者 runtime 才可运行一次；当前没有导入候选、构图、Torch、模型、native、Decimal 根或科学执行。旧 15 计划包、旧四成员 storage210、旧三成员 direct 和所有负结果保持原样。

## 1. 固定问题与新接口

唯一请求是 davis:train:bear:w0000，不再抽样寻找有利分支。原 decoder family、固定偏好 δ=1、ρ=.02、λ=.005、β=.1、M=4、R=.03125 的真实 binary64 字节及原 8 个生成槽和额外 1 个 setup 层保持不变。三个成员是 controller/image/video；controller 在实际一张 setup 票已 pending 后读取过去特征、验证 train bank、计算解析界或调用一次 native，并把完整 value_json 与 storage_proof_json 原子持久化。没有 decision 第四成员。

新 V2 核心 source generation 是 0961f0331f5dda83744b3622299c807106e387463a37755711712b42e25fe7c4，原始 freeze 为 002290845b8695e53472f68f1e55f4a307e70947ec61b12ce5d361405cd45ba0。此前 ROOT 源码门通过只覆盖源码，不冒充本次模型/owner 实际资格。

同任务两种执行者保留不同 Binding、policy 和完整来源；共同问题逐字段比较请求、过去输入身份、原模型代、偏好、价格、8 槽、四轴预算及输出时点。动作候选仍为已固定的 15 个前加载可执行计划（absent/learned/copy × video0..4）；生产解析支配可能只保留 copy 的子集。只对这个 catalog 作经验模型比较，不声称任意调度、读出反馈策略或全局最优停止。

每个 owner 的硬门为 dense_macs=2506240、neural_calls=10、events=476、output_bytes=52288、最多32个管理操作、4MiB serialized retained。setup 是真实一票100000 ticks，加预声明 flat host 1000000 ticks；观察到的 native W 再按一 tick 一费相加。新 query/proof/哈希/codec/加载/资格观察的 CPU 时间都记录；flat 不是实测 CPU 定价。完整测量 host 费用及其净 NDU 继续为 null。失败 native 未产生可验证 W 时总 W 及完整失败费为 null，不能填0；post-W 注入失败保留真实 W 和声明费。

## 2. 源、输入、环境与权限

新 canonical namespace 是 shared_capture_three_setup_qualification_v1；所需原代码从 Copy15 qualification V2、storage V2、four-member pure component 和 three-member core V2 逐字继承，元数据逐项列原路径/bytes/SHA256。资格中只运行显式新入口，不运行任何旧资格入口。旧 actual 输入 manifest 的 execution=true 是历史事实，绝不是本次授权。新 RUN 必须由 ROOT 单独批准。

--inputs 指向原已批准35件输入清单的一个完整只读镜像，--inputs-sha256 从原 ACTUAL_INPUTS.json 实际读取，不能猜或重新标签。原 train bank、collection/scorer/native 资格原件和 ELF 沿原 pin。输入前后全清单仅做字节身份检查；未来 target 不解码、不进入选择器或本次模型值评分。新科学 RUN 尚未创建。fresh 子进程只有原 POLICY_MANIFEST 与精确 model_assets；没有当前 raw、train bank 或 native binary，且旧 RestoreInputs 白名单会实际拒绝额外文件。

固定 Python3.12.3 / Torch2.9.1+cpu / CPU / little endian，单 CPU affinity，逐进程 AS16GiB、FSIZE4MiB、实际整树自有 cgroup memory.max=2GiB。源码内读回真实 self membership、memory.max、CPU affinity、AS/FSIZE；外运输必须保证所有后代留在同一资源树，截止后杀净并 ECHILD/静止后才归档。不能把请求参数当实际资源证据。固定23,738,064B ELF 超过普通云单私有输入4MiB，且本协议输入数/整树门也不匹配该路由；由 runtime 保存正常路由证据和明确兼容路线，不拆 ELF/不调门/不绕过准入。

## 3. 固定调用顺序与计数

完整执行顺序为：

1. 新三成员 pure/typed-wire/SQLite 资格68项：pure8正+12拒绝；真实 owner2正+20拒绝；catalog/180prefix/structural envelope3正；codec6真实Tensor字节往返+1计数正+16拒绝。合计20正、48拒绝。literal Tensor 只验证编码，不构造科学 decoder 调用。
2. 一个 ModelPool，普通路径 A=fixed_direct_copy4，普通路径 B=prefix_bounds_then_one_native；A、B 都真实执行同一个 bear。B setup 后、slot0 前做固定25个 value/query/同 owner anchor 拒绝，完整 before/after 深复制，不能用共享可变 list 比较。
3. 第三个完整轨迹是 B 的提交后退出与 fresh 恢复，不追加第四条普通对照。crash 子进程实际调用原 complete_batch 成功后、桥返回前，于固定 slot1 退出79；真实 DB slot=2、本地slot=1。fresh 进程检查全3成员 epoch+1、revision/state/binding不变、完整 value/proof 不变，无 planner、raw 或 native 能力。执行剩余6槽及 cleanup/close，原 outbox 可重复读取不增费，最终本地确认仅回收 retained。
4. 四种固定收费失败：bank identity 错；实际 malformed stdin native 非零退出；实际有效 native 完成并持久化 W 验证后，显式注入 post-W/pre-controller 持久化层 OSError；实际 video stem post-hook 返回后抛错。后两者分别说明“人为持久化故障”和“真实完成神经核后故障”，不能互换名称。所有失败保留预扣，不免费重试或 restore。
5. 模型、调用、失败、输入/源前后身份及所有先前文件封存为 SELECTION_SEAL。此后仅重建已经真实运行的 fault group，做9个实际 raw TSV parser 拒绝，0新增 native/NN。此前任何 qualification_reference/tq_numeric 导入均拒绝。
6. 最后导入原独立 Fraction/Decimal 参考，核全部生成计划和实际 native state/action/policy intervals、setup 与完整声明价比较。参考不得反馈先前选择，后验值正负都保留。

设普通 B 的实际计划为 copy_video k（0≤k≤4），是否真实执行 native 为 b∈{0,1}。恢复前缀恰复现 B 的同一选择，但各自 Binding/owner 不冒称逐字相同。实际 NN root 总数必须为 8+2k+2k+1=9+4k≤25；总 native 启动必须为2+2b≤4：两次固定 fault（一次成功 native 后人为失败、一次原生非零失败）加 B 普通/恢复前缀各 b 次。禁止把 stop/历史复制记录累加成多次调用。

视频 k>0 的 MAC 是 546816+411648k，events=192+64k；k=0 两项为0。总上界为7309312 denseMAC、1600 block events、156864 logical output bytes。三条完整 owner 操作合计20+2o(k)，四故障另6；o(k)=13+2k(k<4)，o(4)=20，所以总管理操作≤66，分属各自 owner。fresh suffix 操作9/9/11/13/14，对应 k0..4。实际计数逐行核原 hooks、whole pending batch、每张票、每槽费用、输出字节及最终余额守恒。

同一固定 bear 没触发 analytic_direct 或 one_native 时，缺口单列；不换样本，不用 fault 的强制 group 充作生产分支覆盖。core_functionality、empirical precision、algorithm branch coverage 和实际经济收益分别报告，不用一个 passed 混合。

## 4. 数值资格、费用与原始证据

独立参考使用原封存 qualification_reference.py 7113a2d4ebdc2dc6cd13762de3e565cfaa5739ee600987ad45ec443cfb7db51d，Decimal100位、每根280步二分、残差≤1e-70、比较余量1e-60。它是独立数值对照，不是严格浮点舍入界。真实 binary64 profile 转 Fraction，所有原 terminal floor 均用有理数；absent/learned/copy 的 k=0 分支实际纳入资格。

本次预声明共243根：15计划×8层×量化/未量化两种=240；三条完整实际轨迹各一个 setup 外层=3。这个固定任务值表只在封存后构造一次；每个 native chain 的完整输入费用、paired terminal law 与层序需匹配独立生成的同表，再用保存的8个阶段值核所有 STATE/ACTION 以及独立 selected-policy 区间，不重复计算每节点根。已声明这种缓存，不能伪称每个 native 节点都另算根。fault 的有效 native 也独立核同一表，0额外根。

每个原 native RECEIPT.json 保持 W=null；后写 VALIDATION.json 才有已验证 W，必须与原输入/输出 SHA、returncode0、RETURNED、无 retention_errors 逐项相联。原 RECEIPT 不改写。量化误差方向、全部15计划 regret≤报告门≤1e-8、selected interval 覆盖，以及原 profile/rates/8+1 层都分别检查。只有模型值比较，没有新的未来质量评分或独立 conditional calibration。完整实际 host price、真实模型误差及真分布 regret 未知为 null。

模型/源码/参数/flags/RNG、每个 deep before/after、尝试/失败/恢复、raw-before-admission、retained-before-ack 和每个 stage 全保留。所有普通异常的主错误及 traceback 优先保存；kill/wait/flush/fsync/close/读回异常作为 secondary，不覆盖主错误。COMMITTED_EXIT_79 是真实原事务之后的证据；只看普通最终 RESULT 不足以证明恢复。fresh RESULT 的 host 时间明确只是最后片段，完整恢复时间另由父进程两 child receipts 与恢复 supervisor 给出。

## 5. 首次硬资源门

全科学入口内部240s，crash内部85s/父wait90s，resume内部55s/父wait60s，子退出清理最多5s；整科学树300s、最外层360s。native 原 per-call 30s/1e7 及 host45s/清理5s 不变。CPU/AS/cgroup/FSIZE 按第2节；不得根据结果增时或重试。250万个 model MAC 之类单 owner 限额不替代本资格全部模型调用的累计计量。

资格 workdir 所有逻辑 regular files，包括失败部分、SQLite、私有 F32、fresh model_assets 和最终manifest，≤1024件、总≤128MiB、单件≤4MiB。FINAL_ARTIFACT_MANIFEST 对其自身 bytes/count 求有限固定点，再读回所有原件。这个门不是整个外运输已满足任意云 artifact contract 的证明；运输须另外封存自己源/回执/平台保留量后的完整交付上界，不能多 job 分割绕过总帽。

最终接受必须同时满足 authoritative exit0、全固定科学门、源/输入不变、完整manifest/字节读回和外运输全后代停止。末端写报告、manifest 或保留失败会使实际退出非0；不能只凭提前写的 passed=true 宣称通过。任何失败原件保留，没有第二次科学尝试。

## 6. 公私白名单和后续状态

PUBLIC_OUTPUT_POLICY_V1.json 显式列 metadata/数值结果白名单。SQLite/sidecars、EMISSIONS.f32、fresh_inputs 全目录、BAD_BANK.json、任何原 private input/weights/Tensor 均私有。公开的 owner/controller/value/proof/receipt JSON 仅含状态元数据、数值law摘要、哈希和票据，不包含神经 Tensor/raw pixels。原源码与协议可公开；native ELF/target 不入Git。混合目录按文件精确分流，不能因含 private 名字漏掉允许metadata，也不能整目录公开。

当前状态仍是新源码候选，原 core V2 源码门不等于新实际资格。只有此固定请求/固定全容量profile、真实三成员和typed wire 在后续一次执行里通过，才能形成相应有限范围结论。不得继承旧4成员 storage210为三成员全链通过，不把估计模型的正差写成 decoder 质量改善，不把 host 时间单次差写成重复性能基准。

新增覆盖边界：本次真实路径只执行实际选择的 copy/video 前缀；learned image 的新三成员执行链没有新增前向。15×12 的全部状态格式覆盖使用固定 literal 结构与分析上界，不能写成180次真实神经前缀。原 learned delegate 的既有资格仅作精确来源，不能替代新分支实测。
