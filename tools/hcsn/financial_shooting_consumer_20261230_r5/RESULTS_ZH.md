# R5：固定真实金融场的贴现首达与 reset 已完成一次资格

本次唯一科学运行通过全部 **10/10** 固定门。消费已通过全域误差门的真实理想 HX 金融场，做一次射击、两个固定位置查询、一次 reset 商及三个状态参数导数传播；没有重新构建金融场，也没有新增金融 oracle、训练、路径或数值参考。

## 1. 固定对象与结果范围

金融场原件 SHA256 为
`46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`。
原资格结果 SHA256 为
`199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492`。
输入的157片连续 endpoint+q 多项式覆盖[0,16]；消费者逐项重建1256个保存误差身份，提升为3297个精确 Fraction 系数。沿用原保守全域误差上界，小于2e-13，没有重复求值金融模型。

本次固定 D=8/25、epsilon=1/10、q=1、L=16，初始距离 x0=1/2、reset距离 a=17/20、不应期 h=1/5。
U_q(x)是先命中0且未先退出L的贴现首达值。事件测度的 Laplace 算子为

H_q=U_q(x0)/(1-exp(-q h)U_q(a))。

消费者分别给出有限域对象及饱和半轴对象的严格误差传播。半轴值采用单侧截断尾，状态导数采用另行证明的双侧尾，不能把值尾直接充作导数尾。

它不是有限时间计数或 spike current 的求解结果，也不包含金融参数梯度。三个导数只对应本次固定金融场下的 x0、a、h；逐路径命中/reset 仍是离散事件。

## 2. 实际保存输出与误差

同一次射击的两个查询为：

| 精确位置 | 实际 binary64 U | 实际 binary64 U' |
| --- | ---: | ---: |
| 1/2 | 0.40341576199456625 | -0.7492078828695151 |
| 17/20 | 0.2097189136938069 | -0.3940974047622629 |

核心数值值误差最大约3.21721e-17，导数误差最大约6.31864e-17，均通过1e-13门。真实理想场误差仍单独加入，不因核心数值误差较小而省略。

| 输出 | 实际 binary64 | 有限域总误差上界（十进制向上展示） | 半轴总误差上界（十进制向上展示） | 固定门 |
| --- | ---: | ---: | ---: | ---: |
| H | 0.4870425944632474 | 1.00e-13 | 3.15e-11 | 1e-9 |
| dH/dx0 | -0.9045163462651227 | 1.79e-13 | 8.42e-11 | 1e-8 |
| dH/da | -0.18972549926196522 | 1.01e-13 | 4.27e-11 | 1e-8 |
| dH/dh | -0.10096241468333704 | 5.50e-14 | 1.74e-11 | 1e-8 |

精确有理区间与每一项误差保留在 [RESET_RESULT.json](run_v1/science/RESET_RESULT.json)；
表中十进制仅作展示。33项正Taylor和显式余项独立包含 exp(-1/5)，真实分母与实际存储分母均保持至少11/61。实际唯一一次 math.exp、其输入转换误差及四个输出的同存储输入算术误差都被分开记录。

## 3. 十项固定门与实际成本

十项分别为全域FIELD提升、一次solve/两次精确query、精确积分C1接合、核心值与导数门、有限域四输出门、半轴四输出门、独立贴现与算术、固定身份与不可变场、22项拒绝控制不新增科学、全部计数与预算。

| 工作 | 实际数量 |
| --- | ---: |
| FIELD 构造尝试/成功 | 5 / 1（其余4次是预固定非法输入） |
| 合法射击 | 1 |
| 射击分步 | 167 |
| 固定真实查询 | 2 |
| 主 reset / 主 exp | 1 / 1 |
| synthetic reset 拒绝尝试 | 15 |
| 全部非法/不可变性控制 | 22 |
| 场变换项 | 38,577 |
| S舍入系数 / R积分系数 | 8,016 / 8,183 |
| 递推卷积项 / 残差卷积项 | 133,266 / 171,843 |
| 新金融 / 新参考 / 训练 / Monte Carlo 路径 | 0 / 0 / 0 / 0 |

控制数据明确标注 synthetic/not_a_core_query，不能当作真实金融或 ODE 观察。复数、非有限数、bool、未知Real转换、非法坐标、范围、身份及容器可变性均保留原尝试记录。[CALLS.jsonl](run_v1/science/CALLS.jsonl) 与 [CONTROLS.json](run_v1/science/CONTROLS.json) 是原字节。

实际科学段耗时1.5494132559979334秒；工作进程至科学产物结束1.61567856601323秒；包装器至最后ZIP归档前1.7912419789936393秒。这些是本次小实例的实际成本，不是与其他网络的性能基准。

执行为 HeptaRuntime ROG CPU fallback。父进程和工作进程实际均固定在逻辑CPU 0；父进程RLIMIT_AS=256MiB，工作进程RLIMIT_AS=512MiB，合计地址空间上限768MiB。外围运行时最大容器上限4.5GiB是动态预算天花板，不是本次内存分配或观测使用量。工作进程峰值RSS为55,255,040字节，父进程峰值RSS为39,825,408字节。内科学预算180秒、工作进程墙钟240秒、外围监督360秒均未耗尽。

原资源握手、工作进程终态、前后18个源/输入身份和 owned_worker_reaped=true 均保留。没有声称云资源release：本请求从未创建云科学分配。

## 4. 云路线、源与唯一执行身份

Colab 正式plan在提交前以 COLAB_SOURCE_LIMIT_EXCEEDED 拒绝；Kaggle正式plan在提交前以 NO_READY_ACCOUNT / HTTP401 拒绝。两家都没有execute或科学分配。之后仅将运输provider标签改为真实ROG，科学源、预算和manifest保持不变，执行一次。

| 身份 | 值 |
| --- | --- |
| request_id | hcsn-financial-shooting-reset-20261230-v1 |
| 科学UUID | 17afec4c-b43b-47f6-85a9-3b832662d5a8 |
| ROG durable job | 1a2cc1404aa-13a23-4656 |
| 科学源码提交 | b2107d9117126121a1ab6eb560dbe74095ed8078 |
| 清理竞态修复后的包装源码 | 0951a0b75b7da4a7ae033fa9590a0f895ae28f94 |
| 执行manifest SHA256 | e69a2e1aadf0e31b92bb98e28a5b5b4d529dd63e997a41fe41dc71573a5383b1 |
| 实际ROG payload SHA256 | 41349d6d9740455a3f772e5fc8f69364f4bc8707d630a37fce727fb2c059942e |
| 原ZIP SHA256 | e40149c7ba5c7b9aa2a4300e34c4c70cffd5d3a2b1721e81bb0355b8c87814c6 |

ROG终态 succeeded、exit0、日志完整且持久、无超时/自动重试、stderr为空。gate只写入一次，工作进程已reap。初版包装的静态记录保留为历史；实际执行明确绑定0951修复版，不混用初版运行身份。

## 5. 独立保存检查与完整原件

[完整原始ZIP](run_v1/FINANCIAL_SHOOTING_RESET_R5_V1.zip) 为3,642,312字节。保存身份检查逐文件验证全部原manifest和科学FINAL_RECEIPT，并确认独立MAIN_QUERIES/RESET_RESULT/CONTROLS与原SUMMARY一致；执行UUID为7d7fd774-be64-417a-b803-a92ec99555e2，耗时0.061928805022034794秒。

冻结的 [review_saved.py](review_saved.py) 随后只读取原SUMMARY和CALLS，完成8/8组检查、64个有理端点组合、独立正Taylor折扣重建、8个总误差门及全调用计数核对。没有导入金融/ODE/消费者，也没有调用exp。新检查UUID为e9f2eaf5-83ac-4b2f-8dda-cefb2594cd69；算术0.011013857001671568秒，含资源包装0.01761296999757178秒，实际1CPU/128MiB地址空间限制。输出SHA256为
`998694867bc0918f87811cc939350354f4b722fe989fe4aab7ee219e2152d92e`。
该检查范围是保存的标量包含/误差算术和日志，不冒称重新验证全部ODE残差。

run_v1/science 中提供便于阅读的原件副本。完整大文件 RESULTS.json、RUN_PROGRESS.json、STEPS.jsonl、LIFTED_FIELD.json 等全部在原ZIP中；没有从SUMMARY重构原结果。原ZIP的完整成员清单见RAW_ARTIFACT_MANIFEST.json。

保存算术可独立复现，使用新的输出路径，避免覆盖原执行身份：

```bash
python3 -B inspect_archive.py --archive run_v1/FINANCIAL_SHOOTING_RESET_R5_V1.zip --destination /tmp/hcsn-r5-new-review
python3 -B run_saved_review.py --source review_saved.py --summary /tmp/hcsn-r5-new-review/science/SUMMARY.json --calls /tmp/hcsn-r5-new-review/science/CALLS.jsonl --output /tmp/hcsn-r5-new-review/NEW_REVIEW.json --resource-output /tmp/hcsn-r5-new-review/NEW_REVIEW_RESOURCE.json
```

新的运行将有新的检查身份，不是重放原始时间数据。科学重新运行仍应遵守既有固定协议和独立资源包装，本归档步骤没有再执行科学面板。
