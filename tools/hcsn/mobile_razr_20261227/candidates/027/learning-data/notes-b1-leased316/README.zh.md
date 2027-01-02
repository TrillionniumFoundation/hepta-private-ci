# 027 NPU leased316：真实 B1 轨迹与权重 ABI 接线

本交付已完成同一次历史 027 NPU Notes B1 的真实数据提取、动作效果关联与 phone head ABI 核验。12 个候选保留原 32 维输入、71 维 readout features 和 28 维输出；只给 4 个实际执行且有独立效果读回、原 owner commit 的坐标正标签。没有训练、没有写入权重、没有新手机测试。

## 原始任务与已通过 027 NPU 记录的关系

确认为同一次：发布记录 `candidates/027/continuation030/ACTUAL-NPU-NOTES-AND-RELEASE.json` 的 `original_records_archive.sha256` 与本次读取的整个原始归档完全一致，并明确 scope 为 `ONE_ORIGINAL_INSTALLED_027_PHONE_TASK`。随后逐项核对原 Start、task、runtime binding、JNI journal、workflow 和原 owner trace；没有把其他 episode 或当前 030 业务拼接进来。

- 原始归档：577612 B，SHA256 `96a4d648de734f4a08277ca9b825a0390a4d28a921950a0700847085b671c82a`。
- 原始 HOST 归档路径：`/home/qq/hepta-razr-daf91a-20261231/release022/continuation029-notes-b1-originals-a1/ORIGINALS.private.tar.xz`；只读归档 job `1a2d0fc19cc-5600-5d6`。
- 原 Start/capture job：`1a2d0f4c095-5600-567`，idempotency key `daf91a-root029-notes027-npu-start-b1-once`。
- 原 session：`/home/qq/hepta-razr-daf91a-20261231/release022/controller568766027-r1/runtime/controller/sessions/notes027-npu029-b1`。
- Task：`62c324d39d904cf7a1ef61246efe32e8`；workflow：`c9df28150523408fa02c16b9566d79bd`。
- Scope SHA256：`b087b5eec1b9cace0b8990754ae3feacd19d4d27532d1664608283d68170bb71`。
- 实装 027 APK：`7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50`；实际 JNI：`5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca`。
- target 为 user10 的 `com.philkes.notallyx`，UID1010490，业务虚拟 display1044；数值 owner 为 Hepta UID10481 / PID12734 / TID8016。
- 原始 capture 的 `KeyError: raw_journal` 失败仍保留。后来已发布的独立完整 consumer 结果与本次原档相同；本次没有重跑该完整业务 consumer 或重新证明当前设备状态。

全部原始文件均从固定归档读取并核对原 INDEX 的 2036 项 size/SHA。原文件直接副本与 commands stdout 重复件只取一份，避免把副本计作额外训练数据。

## 12 个候选、5 个效果与4个提交

事件索引为原 workflow `/hcsn_policy/events` 的零基索引。完整候选键为同一个 episode 下的 `(owner_round_id, owner_candidate_id)`，都在 EPISODE.json 中原样保留。

| 原事件索引 | 原角色 | 原 selected head | 本次监督 | 效果 child |
|---:|---|---:|---|---:|
| 0 | CREATE | 21 | unknown | — |
| 1 | OBSERVE | 20 | unknown | — |
| 2 | CREATE | 21 | head 21 = 1.0 | 1 |
| 3 | OBSERVE | 20 | unknown | — |
| 5 | TITLE | 22 | head 22 = 1.0 | 2 |
| 6 | OBSERVE | 20 | unknown | — |
| 8 | BODY | 22 | head 22 = 1.0 | 3 |
| 9 | OBSERVE | 20 | unknown | — |
| 13 | REOPEN | 21 | head 21 = 1.0 | 5 |
| 14 | OBSERVE | 20 | unknown | — |
| 16 | FINISH | 23 | unknown | — |
| 17 | OBSERVE | 20 | unknown | — |

4 个正标签分别为实际 CREATE→21、TITLE→22、BODY→22、REOPEN→21。BODY 与 TITLE 都使用 head22；没有把 BODY 错配为 head23。原高层 CREATE（事件0）有明确 `uninvoked_discard_no_state_commit`；6个 OBSERVE 未执行；FINISH（事件16）没有对应 dispatch/commit，因此均保持 unknown。原工具 Back 确实发生且有独立保存列表读回，但没有模型候选坐标或数值提交，也保持 unknown。

每个正标签关联的链条为：原 candidate key 与 source observation/node → 原 owner `actual_dispatch_uncommitted` → 完整 action receipt 原字节SHA → 独立完整 AX 原件 → 原 `verified_effect_commit` 的同一 candidate/attempt/parent state。原 commit sequence 为11、17、23、29，对应 owner trace 零基索引10、16、22、28。

12×28 共336个坐标仅4个为1.0，其余332个严格为 JSON null 且 mask=false。没有生成负例、没有把未知候选转为零目标、没有自动指定 protection。

原 workflow 147612 B，SHA256 `ae6c7e61cdbdea89596f6037dc90a06d13b7da7fcb20d9fff661e15735355012`；归档 member：`session/entry-1798802067394922274-capture/after-capture-general-06.json`。其 `/hcsn_policy/events` 保存12个候选和5个effect；`/hcsn_policy/owned_state_trace/events` 保存4个原commit。所有完整 HOST 原路径、JSON pointer、size/SHA 已写入 EPISODE.json。

### 五个原始 dispatch 与 post-AX

以下文件都位于该 capture 目录，文件名缩写仅为节省表宽；EPISODE.json 中提供完整 archive member 和原 HOST 路径。

| child / 动作 | 原 dispatch 文件（size；SHA256） | 独立 post-AX 文件（size；SHA256） |
|---|---|---|
| 1 / create_note | `after-capture-general-11.json` (5604 B; `f783188b03422a12dfd2b5246057de98d64c389e7362d6593a1bea1c0747f28c`) | `after-capture-general-27.json` (17390 B; `9e5cf5d9ff71c4cf696adee21f988051cd90e0550f093a3543d73ec44a4b098d`) |
| 2 / title_value | `after-capture-general-14.json` (22664 B; `c733353be806555d6f2b2cd3d0fe0122d9e3128ab10dda16119bf346473dce53`) | `after-capture-general-28.json` (17657 B; `8d62cc14cd546bf554b523dd0c15f62c9880bc1286531b3feb23a848c6ced9bd`) |
| 3 / body_value | `after-capture-general-18.json` (22752 B; `0dfbe4ea8f9932dfe0eb78dd837bc3c20c065693aa4d66d807611aee2cf6615d`) | `after-capture-general-29.json` (18000 B; `feda0787c241c3e213e1b708c5a5b52a7092df8cfee50e3133fe51ba03dc3176`) |
| 4 / leave_created_editor | `after-capture-general-22.json` (26822 B; `1dc232d70fea01068e425074bd761d8197601d4066b3dcd8a7f445c4d31cb78b`) | `after-capture-general-24.json` (30836 B; `fd9294727328101aa3cf9408435b6f93f7f36a0fe7e38347ad7745b747c84ccc`) |
| 5 / reopen_exact_title | `after-capture-general-25.json` (5617 B; `1577b2101838dc50917cf9831270361fed6df7b04c6e418ada4621ea601269d6`) | `after-capture-general-30.json` (17982 B; `19f81aa72b61effbf12b366ac3f06c3b80516da20207fe03f9f855cccfb308d7`) |

独立 post-AX 检查包括空白 editor、实际标题字段、实际正文、Back 后同一列表卡片的标题/正文，以及重新打开后的完整内容。原记录没有单独保存5个最终 pre-input fresh observation 的完整 AX 文件，本交付没有补造；完整 action receipt 中的 final read 仍保留。

## 实际 NPU 与28×71 ABI

本次从原件独立核对了195个 JNI receipt（call_sequence1..195）：open1、begin_event16、dense176、retire1、close1。16个数值事件各有11个有序slot；176个dense均有原始 fresh QNN execute/profile成功与正3004事件，另有1次初始化 affine。close 原件明确 bank/control/runtime/environment 已释放且 cleanup_known=true，没有以PID退出推断。原 runtime binding 与这些回执均绑定上述同一个 task、worker和JNI。

这是原 027 自定义 HTP scalar FP32 路径；没有HMX执行证明，没有硬件精度观测，也没有新group6端到端性能结果。176个dense不是176次新实验；12个候选加4个receipt commit forward正好对应16个历史模型forward。

| 项目 | 实际ABI |
|---|---|
| `leased316` | 316个F64 recurrent state值，不是316个权重 |
| 中性输入 | 32；`hepta.phone-neutral32-owned-notally.v1` |
| recurrent主干 | 2×64；state由boundary128、ready128、memory60组成 |
| readout features | 0..63 hidden；64..67四路memory；68 receipt fact；69 unknown flag；70常数1 |
| 原主干readout | slot9 / Java weightIndex18，28×71 |
| 独立phone readout | slot10 / Java weightIndex20，28×71，1988个F32，7952 B，无头部，little-endian row-major |
| 现有编辑器 | `hepta.phone-effect-support-28x71.v1`，可改head21/22/23；column68/69保持0，其余25行保持原0字节 |
| JNI参数 | 39368个F32，包括主干/原readout及独立phone readout；两个head bias各28个固定+0不在flat输入中 |
| phone head身份 | `936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929` |

已完成三层实物核对：7952B原head文件 = 编译C的`lsq_w10` = 实际5851…JNI ELF中`lsq_w10`符号7952B（section9、file offset162228）。实际native build/source manifest的C/header/JNI输入pins也核对一致。不是仅按类名推测ABI。

进一步把12条实际features71按原顺序进行HOST F32输入、独立乘加舍入和零bias的phone-readout重放，336/336个F32输出位模式与实际轨迹`phone_heads28`相同。这只检验readout接线；没有重放完整F64 recurrent state，也没有新手机推理或性能测量。

## 权重编辑后为何必须生成新的native版本

实际027 `nativeAllocate` 接收39368个float和原stem/head identity；`htpa_allocate` 在分配前调用 `htpa_backend_validate_weights`，后者逐bit比较全部flat weights与编译进`lsq_parameter`的常量。Java `LeasedStemHtpDense` 同时固定STEM_SHA/HEAD_SHA。因此单换7952B asset会被合法身份/字节校验拒绝，旧bank没有任意热换head的运行接口。

已有 `prepare_readout_native_candidate.py` 能为新的head生成C/header source pair，并精确验证除head目标坐标及身份外的保留；它不是缺失工具。历史候选只修改row21/col70一个系数，输入明确是synthetic-build-input training/heldout，属于HOST编译输入实验，不能当作本次真实B1训练或手机能力提升。

实际可继续的接线是：先取得另一个独立episode的真实验证坐标，确定protection与stored-F32 update预算，再让现有checked_edit使用本交付的71维数据。被接受的候选随后需要新的C/header、实际JNI编译、Java/config/manifest身份绑定和新runtime generation/新graphs，最后由root执行原deadline和数值门槛下的手机资格与业务回归。这个步骤不能用当前GPU28×33模型的权重ABI代替，也不能让旧compiled bank接受不同head而不重建身份。

当前只有一个独立task episode。不能将6轮或12个候选拆成“独立heldout”。`EDITOR-INPUTS.partial.json`故意保留protection、validation和budget为空，`complete_checked_edit_request=false`，也没有调用fit。

## 交付内容与复现

- `extract_leased316_b1.py`：固定原件的HOST只读提取器，参数均显式给入，无手机/网络/模型写入接口。
- `extracted-r1/EPISODE.json`：12个原candidate、5个effect及4个有来源的坐标标签。
- `extracted-r1/EDITOR-INPUTS.partial.json`：与既有28×71编辑器同形的features/targets/mask；未完成训练请求。
- `extracted-r1/NATIVE-ORIGINAL-INDEX.json`：195个原JNI回执的原路径/SHA/操作/event/slot索引。
- `extracted-r1/RESULT.json`：实际本次提取结果和全部输入pins。
- `ABI-SOURCE-BINDING.json`、`native-readelf.stdout`：实际编译来源与ELF phone head静态字节核对。
- `execution-r1/ARGV.json`、stdout/stderr/EXIT：实际本次HOST执行原件。原提取在workspace完成；随后该分区满盘，全部源/结果原字节移至/tmp，保留结果中的原执行路径。

复现命令（给入上述实际pins对应的文件；输出必须为新目录）：

```bash
python -B extract_leased316_b1.py \
  --archive ORIGINALS.private.tar.xz \
  --head original-head.f32le \
  --parameters lsq_parameters.c \
  --published-result ACTUAL-NPU-NOTES-AND-RELEASE.json \
  --start-record ACTUAL-START-AND-COLLECTOR-FAILURE.private.json \
  --out fresh-output
```

本交付没有复制SDK、JNI binary或权重payload。原数据/模型输入继续引用其冻结来源。该历史成功episode不解除当前Calculator owner阻断，不是当前030或新的group6数值资格，也不构成通用RSI foundation能力结论。
