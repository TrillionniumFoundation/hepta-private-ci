# 同 capture 的 15 项 copy catalog：唯一实际资格与完整负成本结果

本包保存一次已经完成的固定资格：四个开发请求在 15 项目录中都选择了 `copy_video4`，输出逐对等于对应的 `direct_copy_and_video` 基线；把 setup、执行与末槽费用全部计入后，四个净值差仍然为负。功能、数值、恢复、计量与保留门通过，不能据此称 NDU 比直接 copy 基线更优。

唯一科学作业为 `1a2c69eb8f4-49c7-21210`，权威终态 succeeded / exit 0。科学资格文件 SHA256 为 `27182edaad4dd4d81cfef95bd7a831f2be881b7ea46006329be69d8e72de5fb2`。ROOT 的独立只读审阅完成 2,122 项身份核对，并核对 1,725 条已保存 STATE/ACTION 区间、75 个完整计划及 2,538 个既有根的残差，没有重新求根、运行模型或改变原结果。

## 实际范围与计数

| 项目 | 原件记录 |
| --- | ---: |
| 完整常规、强制分支及恢复路径 | 11 |
| 固定最终资格门 | 16，全部通过 |
| 实际 neural forward 调用 | 91 |
| 实际 dense MAC | 25,169,408 |
| 实际计量事件 | 5,212 |
| 逻辑输出字节 | 572,032 |
| native 尝试 | 16：15 成功，1 次预声明收费失败 |
| post-seal Decimal 根 | 2,538：数值审阅 2,340，terminal 审阅 198 |
| 新训练更新 | 0 |
| 保留的公开原件映射 | 683 |
| 保留的私有原件 | 110 |
| 完整物理保留 | 1,670 文件，93,132,731 B |

这些是实际计数。预声明 101 次 neural、26,733,568 MAC 等是上限，不写成实际消耗；`model_roots` 一类旧源码字段在此阶段指 neural 调用，不能和 post-seal 的标量根混为一谈。收费的 post-stem 失败已包含在实际物理计数中。失败 native 的 work 与 utility 仍为 null，没有用成功调用均值、预算上限或零值补齐。

原生成功 work 从每份原 OUTPUT 的 ROOT 行与匹配的 VALIDATION 交叉读取。原 spawn RECEIPT 中的 W 为 null 时仍逐字保留；审阅没有改写它，使其看似直接记录了 W。全部输入 TSV、输出 TSV、验证记录及 stderr 都按原字节发表。

## 四个完整净值差

下表仅为阅读方便显示有限位数，完整百位 Decimal 字符串保存在原 TERMINAL_AUDIT 和 ROOT gate 中。收益符号未被舍入改变。

| 开发请求 | 选择 | 三组成功 native 的合计 W | setup 计价 | direct setup | ex-post 完整净值差（NDU − direct） |
| --- | --- | ---: | ---: | ---: | ---: |
| train / bear / w0000 | copy_video4 | 166,846 | 1,466,846 | 1,100,000 | −0.00004433440652945752 |
| validation / blackswan / w0000 | copy_video4 | 167,296 | 1,467,296 | 1,100,000 | −0.00004437860570989461 |
| test / bmx-trees / w0000 | copy_video4 | 162,716 | 1,462,716 | 1,100,000 | −0.00004393336041889813 |
| test / scooter-black / w0000 | copy_video4 | 165,480 | 1,465,480 | 1,100,000 | −0.00004420145420966452 |

四个 estimated setup 净值差也都为负。最后一个生成槽还有原声明的 100,000 费用差，不能仅减去 native 求解工作就称完整 setup 已占优。本文不把尚未实现的剪枝、更少分组或假定 W=0 当作已测正收益。

这里的净值基于冻结偏好、计价与有限目录。目录内观测到的未量化 regret 为零，不等于整个全局 portfolio、任意连续生成器或真实条件分布的最优性。ROOT 保留 `strict_full_setup_float_interval=false` 与 `true_conditional_bound=null`。百位 Decimal 比较是数值观察，不是补出的严格舍入证书或独立真实律误差界。

## 输出含义与基线可比范围

每个正常 NDU 路径的 copy 图像与 video 输出均与对应的 direct 基线逐对精确相同。相同 payoff 和资源允许该固定计价比较，但两边完整绑定身份并不相同，原 `full_bindings_differ=true` 继续保留。两个强制 learned/absent 分支用于接口与执行语义资格，不混入四个正常最优选择的收益表。

图像 copy 使用同一 capture 中已经观测的帧。它不是未来图像生成能力，更不是四模态 foundation model。四个请求属于已经接触过的开发观察；split 名中出现 test 不产生一套新、未触碰的独立条件校准数据。旧 selector、原初态弱信号、训练的负质量结果和 metric 的 UNKNOWN 状态都没有被本次资格覆盖或改判。

本次目录有八个生成槽和一个独立 setup 逆变换。已保存的计划、收费动作和 terminal 审阅各自的时序、费用范围沿原协议解释；不得把 setup 重命名为第九个 generation 层。

## 收费失败与真实恢复

本轮保留原 paid native failure、post-video-stem failure、raw-before-pending 拒绝、owner 与接口拒绝的全部实际记录。失败之后发生过的工作不会因为最终资格通过而被抹去；未知 work/utility 不伪装为已测零。

恢复路径含预声明 exit 77 与 exit 78、三个不同进程 PID、四个 epoch 2 fence、pending copy outbox 的两次读取，以及一次仅完成 close 的后续动作。原 fresh 输入白名单、各 child 的 stdout/stderr/receipt、owner 状态和费用关联完整保留。恢复没有重新规划或重新读取原 raw 输入，也没有新增 native 调用；本地 outbox acknowledgment 不等于外部收件方已收到内容。

两个原限制单独保留于 `evidence_v1/source_metadata/qualification_v2/REVIEW_LIMITATIONS_V1.md`：

- L01：recovery 的最终 RESULT wall 只覆盖最后一次 fresh close 片段。三份 child receipt 各自计时不含父进程复制与协调，不能相加后冒充完整端到端恢复 wall。
- L02：原 simple-finally 结构不保证每一种可能的第二异常都得到完整保留。本次实际证据通过，不扩张为任意异常情况下的通用保证。

## 资源、清理与容量

固定环境是 Python 3.12.3、Torch 2.9.1+cpu、CPU float32、单 CPU affinity / Torch 单线程；逐进程 AS 16 GiB。原 540 秒内部、600 秒科学树、900 秒外任务预算保持。entry 约 83.998722 秒、监督科学约 84.434402 秒、driver 到 receipt 约 86.468040 秒，各自范围不同。公开 H receipt 未给出的完整 outer duration 继续未知。

运输请求了 cgroup 2 GiB / 100% CPU，并记录了当前进程 membership 与资源读回；ROOT 明确保留 `aggregate_memory_enforcement_proved=false`，因为没有给出整个科学树不可逃逸的独立证明。请求值与自身 membership 不能替代该证明。

subreaper 在后代全部停止且内核 ECHILD 后才读取、摘要和复制科学原件。实际总保留量是事后完整核对的物理文件量，不称作文件系统配额。原私有权重、媒体、Tensor、F32 输出、SQLite/sidecar、原 ELF 与完整变异输入继续留在 ROG；Git 只发布其必要身份和已批准公开原件。原 H 状态中的控制凭证不进入公开包。

## 源码布局与当前主仓的边界

本次核心新增文件在当前目录；固定资格入口位于相邻的 `shared_capture_copy_catalog_qualification_v1`。完整执行时的 133 个科学文件另按原相对路径保存在 `evidence_v1/frozen_repo`，源身份为 `57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe`。它是本次实际通过所对应的依赖集合。

准备时与主仓基点 `cbb73c85bbee1fc699976cb714ede78dcd5d0a9b` 逐项比对：133 个相对路径中 17 个已存在且字节相同，116 个尚不存在，没有不同字节的同名路径。发布只向正式路径增加这次新的 copy core 和 qualification；其余依赖放在独立冻结快照，不覆盖正式模块。特别是 B01 已修复的 program、consumer、source_profiles、native_renewal 均不回退。发布器仍按当前远端状态检查每个新增路径并正常 fast-forward。

因此，“本次资格通过”针对上述完整冻结快照；它不宣称主仓未来任意依赖组合都已执行过相同资格。核心与资格在 canonical 位置的字节，与冻结快照内同名文件相同；原源文件中的 SOURCE_ONLY、pending input 等历史声明不被改写为事后状态，实际授权与结果由独立 RUN / receipt / ROOT gate 关联。

## 公开证据导航

- `evidence_v1/PUBLIC_ARTIFACT_MAP_V1.json`：全部 683 个公开原件到唯一发布位置的逐项映射；其中原 science_repo 成员映射到冻结快照，避免在 actual 目录再存第三份。
- `evidence_v1/actual_originals`：原非源码公开结果、完整数值/费用记录、失败和恢复日志。
- `evidence_v1/actual_sidecars` 与 `evidence_v1/actual_collection`：外层运行、保留、容量与只读收取原件。
- `evidence_v1/source_metadata`、`evidence_v1/source_history`：core V1、资格 V1/V2、精确修订与未执行草稿历史。资格 V2 只把所有成员已 TERMINAL 时不合法的空 cleanup 改成合法 wait，其他 132 个科学文件未变。
- `evidence_v1/transport`：独立执行、子树清理、公开路径白名单、路由、原构包与最终绑定。首次准备时父文件清单多列一件造成的失败和修正保留，属于纯准备错误，没有重复科学任务。
- `evidence_v1/reviews`：两层源码审阅、同行独审、ROOT 最终执行门与实际数值/身份审阅。ROOT 实际门为 `102ff3c82ab59a7e04bbff2e855ff4861fdac68e75b67dc673e6c1eb4d85c723`。

出版只做不可变字节映射、凭证字段检查、逻辑分组和远端逐文件回读，没有重跑模型、native、数值根或旧实验。每份源、结果和历史记录的完整 SHA256 与 Git blob 身份在 publication manifest 中。
