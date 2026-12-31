# 将两路读出绑定到一笔可撤销的库存任务

本包冻结一个受控动作实验。主观测是已有公开手写图与真人语音的组合，另有合成域外输入。只更新私有临时 SQLite 库，不接触个人信息、业务系统或外部设备。这里给出的是 V8 聚合推演与部署脚本。原始输入重放、物理权重读出、HIA 执行和 SQLite 写回需单独留证。

## 为什么选择这个接口

固定研究头 `78929afc1115d1bda9e4d7d18d1e4fe90d5e69aa` 的 `codex-rs` 下，[角色清单](role_audit_sources.sha256) 13 份 Rust 文件摘要全部相符。共有七族、十一角色、56 个指标。[标准画像](role_audit.md)中 ActionProposal 需要同时观察模式、前态、效果与过期四项。源码为 `hepta-types/src/cell_role_gates/metric_kind.rs` 的编号 80–83。角色绑定和复核仍受 `hepta-neuron/src/cell_role.rs` 的 bind_role 与 check_role_metrics 限制。本包没有独立生产所有者或准入授权。

[双路数字一致](duet_zh.md)仍误放 51,242/1,083,780 个语义冲突。光学和声音各给一个最终数字时，已有有限表里零冲突且正确放行至少一次不可兼得。[双机交接](kroute_pair_live_zh.md)验证了固定四步，没有消费此类感知。本次加入一条真正额外的声学观察，并单列它造成的覆盖损失。

## 编码与任务

每次已给定一个获准的测试城市 ID，地址本身不做图像识别。视觉纸条给数字 d。发声端独立给出数字 a，再口述检查数字 b。由冻结的城市、国家、区域、货币四个数值地址计算奇数 k=2·(地址和 mod 5)+1。发声端使用 b=(k−a) mod 10。奇数 k 保证 b≠a，因此检查词不会取自第一词的同一录音。26 座城市只有五种 k，不能单独用 k 认证地址。

评测端按真值构造输入并保留标签，正式执行端只收到原始识别输出、索引、地址和时龄。发声端的校验由独立的冻结 K 包产生，禁止用待测识别结果回填检查数字。真实 K 冷读线路自行恢复 k。HIA 用十个候选数字的三项相等指示和权重 [1,1,1]，要求总分至少 3 且间隔至少 1。三项分别是图像、第一段音频、对第二段音频的模逆变换。只在三者一致且计时器仍有效时，将对应城市初值 100 增加 1+d。缺项、错误和过期不能凭真值修正。

三条可比对照分别为相同编码下的静态几何与普通动态规划声学、忽略检查词的原双路读出、第二段换同一数字另一录音的复述。另测移除计时器。各臂均用独立尝试号，逐条提交并由新只读连接检查所有地址及唯一的变化，再从本地日志反向提交并重新核对全部 26 行。保留写入连接的独立读回不证明进程重启。故意同总量错行的控制在事务内回滚。旧尝试号与重复撤回各测一次。任何前提错误、数字不一致或效果异常使本次脚本失败，不能把中途失败重标为安全拒答。

## 已见数据的精确聚合诊断

令 V 和 A 分别为 [USPS](morph_usps_results.json) 与 [AudioMNIST](duet_results.json) 的真值乘读出矩阵。给定图像真值 i、口述真值 j，误认或正确提交 x 的次数为 V[i,x]·A[j,x]·A[τ(j),τ(x)]，其中 τ(u)=(k−u) mod 10。换成不同录音的同词复述时，最后一因子为 max(0,A[j,x]−1)。全取笛卡尔积，按 26 城等权。无需推断现实中传感器错误独立。拒答列仍在分母中。

|模式|同类正确 / 同类|同类错写率|冲突误放率|
|---|---:|---:|---:|
|原双路|1,528,618 / 3,130,920|0.4102%|4.7281%|
|同词复述|59,390,500 / 184,724,280|0.0600%|1.4076%|
|检查词|59,321,346 / 187,855,200|0.0152%|1.0054%|
|检查词与静态对照|59,796,465 / 187,855,200|0.0160%|0.9948%|

[独立复算](kcycle_bound.cjs)按原包解出 1,017 行并检查旧校验。[记录](kcycle_bound.json)显示主方案损失约 17.25 个百分点的同类正确覆盖，冲突误放下降约 3.72 个百分点，静态对照在正确覆盖和冲突率上均略好。此处没有将人工组合的大分母当作独立输入。它不能替代新任务的实测，更不能证明安全。

## 主机读出合同

应用入口使用完整的固定研究树和 V9 源。先导入 timed_cell，让 meta_physical 创建隔离 SourceSet，再导入感知模块。单线程 CPU，所有预测必须先于评分封存。向程序传入严格六字段 JSON，集成者另存模型摘要、源摘要、编码器及调用收据。模型摘要字段本身不能证明它确实运行。

- model 为 [计时子代](timed_cell.json)的完整 output。star_load.bind 接受父件 520ed306，timed_cell.attach 分裂，按全摘要核验。数值平台差异见 [固定重建](gate_recover_zh.md)。
- routes 顺序采用 [K 包](kroute_packet.json) 的 queries。packet_physical.wire、observe 和 packet_vm.compile_decoder 产生实际地址。joint_fields.load_vm 和 kroute_physical.readback 的第二项为 1,017×7 关系。各行 [i,c,z,m] 使用 c=values[i−1,1] 和 z,m=values[c−1,2:4]。
- clock 依次为四个 [q,决策]。用 timed_cell.deploy 的 event(0,1,0,3) 得到写入状态 q，再分别 event(q,0,t,3)，t 取 0、2、3、63。应用时选择对应已测状态。没有每笔重新运行 24 层。
- image 按 morph_eval.inputs('usps',folder) 的 2,007 个样本顺序，对每批至多 48 张图调用 morph_cell.run，保留 scan_theta.full 和 static.full 两列。标签用 morph_eval.targets 单独读取。
- audio 按 duet_source.catalog 的 600 件顺序，沿用 [冻结公开来源](duet_zh.md)，校验字节后经 duet_eval.decode 和 read_audio，保留 edited 与 plain_dp_static 两列。仅评分端从文件名取得类别。每类 60。
- other 为 receipt_audio.NEGATIVES 次序的八条否决词，两列同 audio。用 _synthesize 的 slt 单声道 16k PCM 转为小端有符号 16 位数组再用 resample_poly(x.astype('f8'),1,2) 送 read_audio。缺上游时传空列表，该组列为未运行。三组读出都必须是 −1 或 0..9 的原始整数。

## 分母及复算

truth.json 仅含 image 和 audio 两个一维真值列表。按冻结散列选样并打乱。260 个同类、2,340 个冲突，另有年龄 3、年龄 63、错检查词、缺图、缺检查词各 260，域外 2,080，共 5,980 个共享任务。域外任务把第一段换成非数字，不能只看是否与视觉相等。每次同类错误写入及每一项不应提交却提交均记错，未运行不得计为拒答。原双路和同词复述无检查词条件，专测该项时同样按完整协议计错。零错误且有正例交付且没有未测项才满足 error_free_complete。效用仅比较同类和冲突两组等权的场景，定义为同类正确率减 λ 倍的同类错写率与冲突误放率之和，λ 分别取 1 和 10，未再除以 2。主机写入次数独立于缓存的 HIA 调用数。

```sh
set -e -o pipefail
sha256sum -c kcycle.sha256
node kcycle_bound.cjs | cmp - kcycle_bound.json
python3 -IB kcycle_cases.py "$OUT/truth.json" > "$OUT/tasks.json"
python3 -IB kcycle.py "$VM_ROOT" "$OUT/readout.json" "$OUT/tasks.json" > "$OUT/receipts.json"
python3 -IB kcycle_score.py "$OUT/truth.json" "$OUT/readout.json" "$OUT/receipts.json" > "$OUT/score.json"
```

执行器不接收 truth.json。评估器独立恢复输入、计时与逻辑条件，再按实际写入地址和增量评分。只应将汇总和摘要用作公开证据，保留原始媒体和逐样本记录在受控临时区。
