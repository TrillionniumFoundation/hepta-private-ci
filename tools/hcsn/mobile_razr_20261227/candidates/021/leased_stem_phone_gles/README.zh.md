# HCSN 原始核心与独立手机读出的 Adreno 真机验证

本目录提供原始 HCSN 2×64 核心、316 维 F64 状态和独立 28×71 手机读出的 GLES 实现，以及实际 Adreno 830 数值运行结果。当前结果是硬件数值验证；新读出尚未接入 App 业务控制，不是通用手机 foundation 的完成声明。

## 实际设备结果

ROOT 在 razr 上单次执行独立 shell 数值探针。运行使用原冻结模型、原冻结手机读出和三段已保存轨迹，没有改权重、误差门或重新选择留出对。

| 项目 | 结果 |
| --- | --- |
| 后端 | Qualcomm Adreno 830，OpenGL ES 3.2 |
| 轨迹行 | 41 |
| 实际 GPU dense 调用 | 451 次派发、451 次完成 |
| 数值比较 | 18,163 个标量 |
| 最大状态绝对误差 | 3.8400384594350356e-8 |
| 最大特征绝对误差 | 2.4939832643511295e-7 |
| 最大原始输出绝对误差 | 3.34525118494966e-7 |
| 最大手机读出绝对误差 | 4.7448746043343704e-7 |
| 固定门限 | atol=3e-5、rtol=3e-5 |
| 原独立 Notes 留出动作对 | 5 对均通过原支持及 margin 门 |
| 探针总耗时 | 518.54651 ms，包含加载、计算、比较和清理 |
| UI 输入 / Android 虚拟屏创建 | 0 / 0 |
| GPU 清理和原进程返回 | 已确认 |
| 手机暂存文件 | 4 个精确文件及空目录已清理 |

原始设备结果摘要见 [ACTUAL-ADRENO-PHONE-READOUT.json](ACTUAL-ADRENO-PHONE-READOUT.json)。完整私有执行回执保留在其 source_result 指向的文件，SHA-256 为 bb7c0bba994a326a8c4853b6f8e68f817ab100131c387bf56d72be207dd560a0。完整回执包含运行前后手机状态，不放入公开源码目录。

总耗时不是纯推理 benchmark；三段轨迹也不是三个独立成功留出任务。唯一独立成功留出为此前未参与求解的 Notes 轨迹，另两段是已有设计数据。

## 实现与边界

原始 37,380 个 F32 系数完成十次 dense；独立手机读出增加第十一次。归一化、非线性递推、15 模态慢记忆、316 维持久状态、事件时钟和 receipt frontier 保持原 F64 次序。原始输出和手机输出分开返回。

生产公开 loader 只实例化 GLES 内核。共享模式绑定原 GPU 类与 display acquire/release ABI；独立模式要求 shell UID、固定形式进程名和不含旧 GPU 类的 classpath。两种模式之间没有自动回退。GPU 等待使用原事件截止时间；驱动阻塞必须真正返回后才能完成清理，不提供硬抢占保证。

手机读出仅训练 CLICK、SET_TEXT、FINISH 三行，其余 25 行为未训练零值；receipt 两列保持零。五对留出比较中的 OBSERVE 是零基线。轨迹采用原已验证动作分支作为状态父节点，未让新读出闭环操作 App。文字解释、write_note 宏与精确目标定位仍由现有 workflow 承担。

## 构建与复核

source 保存生产 Java，probe 保存独立数值入口，tests 保存数值、生命周期和解析器反例。tests/support 下的 Android mocks 仅供 HOST 测试，不得打入设备 DEX。tools 保存实际构建与验证配方；SDK、已冻结模型、读出和私有数值轨迹按原 SHA 绑定，未复制第三方 SDK 二进制或私有 UI 内容。

[provenance/FREEZE-GLES-PHONE.json](provenance/FREEZE-GLES-PHONE.json) 是实机执行前的原冻结记录，故保留 device pending；本目录的 ACTUAL-ADRENO-PHONE-READOUT.json 记录随后完成的真实硬件结果，两者没有互相覆盖。原 r1 构建配方语法失败也按冻结记录保留，没有计作设备失败或成功。

[CURRENT-UPSTREAM-IDENTITY.json](CURRENT-UPSTREAM-IDENTITY.json) 核对最新已观察主线 54575a03d3a72a409c8c30dce7794c689c191341：leased_stem、direct_stem、foundation、theta_memory 四个完整目录的 Git tree 与原核对提交一致。新局部参数反演与读出预算研究的适用范围独立保留，不据此声称手机语义学习已完成。
