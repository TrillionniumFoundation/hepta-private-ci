# 新七行 Joint / Direct 的实际评分交付

本目录保存唯一一次新候选 S 的公开结果原件。正式科学作业为 `1a2b9143004-49c7-e91`，实际成功、退出码 0、完整 stdout 292 字节、stderr 0，无自动重试或最终归档错误。冻结源清单为 `b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395`，已发布在提交 `7bbcc1f22b5b7362139991c8ee6973a8ee32971e`。该提交是源冻结身份，不代表本次结果已在同一提交中。

## 实际结果与范围

| 固定指标 | 实际值 |
|---|---:|
| Joint 外部 CE | 0.7092975779241191 |
| 新独立 Direct 固定静态集合 15 的外部 CE | 0.7167445333863063 |
| Joint − Direct | −0.00744695546218721 |
| Joint 递归 NDU | 0.6600817943065472 |
| 科学作业墙钟秒 | 594.1675583920442 |
| Python 进程 CPU 秒 | 480.492467413 |

外部 CE 是事前冻结的跨候选主指标；递归 NDU 单列，不能用不同目标的数值大小证明跨方法优势。新 Direct 使用独立单步所得 NPZ（SHA 前缀 `072a7a6e`）和固定集合 15，不是原四臂评估的旧 Direct 集合 9。

七个实际窗口来自两名参与者：P17 四行各权重 1/8，P37 三行各权重 1/6。结果是该固定七行的描述性结果，不是七个独立参与者的总体推断。源模型、两候选权重、完整 G/R、评分源码及目标释放屏障均在实际 T/S 前固定；本阶段没有新增训练、前向生成、编码器更新、步长搜索、DP 对齐、FD 或 VJP。实际评分含 2673 个 named calls、16 个阶段、28 次 native LINEARIZE、161 个 native callback 原返回、42 对 wire 请求/返回、1120 个已有 hard modal payload 的评分。计数并不把完整原件读取、源码/环境检查、归档与读回的 I/O 当成零成本。

数值为原始 log 输入下的普通 F64 CE。IEEE 有向舍入区间验证或严格证书不在本结果声明内。静态 16 集合表仅为诊断，没有根据这些结果替换已冻结的 Direct 集合或回写候选。

文本输出只在已观测字节长度和固定缺失位置上选择 94 个 ASCII 候选；图像、音频、视频缺失位置是固定几何，visible 部分保持原值。原 hard 数值质量是全长度归一化 SSE；因可见部分被精确保持，原量尺包含保留可见内容的贡献。它不是一般变长文本生成或通用多模态语义能力的证明。

## 文件和证据

- `public_originals_v1.zip`：648798 字节，SHA256 `f2d2e24906558c36bbe9fc9a79928e9bb347af63c873c11514d26d337640fb6b`。43 个原始成员，展开 5104596 字节。
- `PUBLICATION_MANIFEST.json`：20951 字节，SHA256 `671e6f47329491460137f3e51edaee2c1aa7c7c8ac358a5c1d97ed2ff12f141f`，逐成员来源、长度、SHA，以及完整远端档案校验摘要。
- `originals/actual/`：原 RESULT、完整 SCORING_RETURN、PUBLIC_METRICS、PROCESS、保存后读回和 cohort 转换。
- `originals/exports/NATIVE_CALLBACKS.json`：从实际关闭的 typed 记录中导出的全部 161 个 native callback 原返回及 receipt，970721 字节，SHA256 `e99a669e6b691aaefe6f8570ef04701c89905c14782235a981d55120cebe6f0e`。导出没有调用 native。
- `originals/admission/`：全量 source/environment/normal 和 science、control 双档逐成员校验结果。
- `originals/normal/`：唯一科学作业完整请求、启动、终态与日志。
- `originals/controls/`：实际输入、发布与 T 原绑定；安装器首次调用名错误及修复的完整历史也保留。该错误发生在科学 S 启动前，修复未修改冻结科学源。
- `originals/frozen_source/`：实际冻结的 9 个源成员与 SOURCE_MANIFEST。
- `complete_admission_normal/`、`readonly_export_normal/`：两次纯读回/导出的完整实际作业记录。
- `LOCAL_READBACK.json`：本地完整压缩包和全部 43 成员的长度、SHA、CRC、EOF 校验通过。
- `download_chunks/`：临时传输分块，不属于发布成员，可忽略。

完整 SCORING_RETURN 保留来源身份和数值图，便于独立重算全部九路径 CE；不含私有原始 target 或已编码模态 payload。完整 typed 科学原件仍在 ROG，未下载到此目录，也不应把公开小包描述为已经发布全部原始档案。

完整科学档案：

`/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/first_scoring_v1/science.original.zip`

306202091 字节，SHA256 `55a081e1ac8c7550a6c83c2ab079ef9d5eac47051ca793eab7fc5b5d9a03371e`。

完整控制档案同目录 `control.original.zip`，1087971 字节，SHA256 `a11629206d48092e1af3c88a5a9fe27530b25b7b8db06c0bc02a3e71fe270724`。

## 独立数值审查的交付边界

数学代理独立数值 reader 的完整源、正常运行记录与结果由其单独发布。本目录不复制或替代该审查。该审查确认当前 Joint 主指标落后，同时发现新七行有两条付费分支取得正的净收益，因此旧两行“所有付费分支都被 Stop 支配”的诊断不能推广。更精确的逐叶符号、菜单上界与舍入差异应引用独立审查原件，不把一个固定候选的失败解释为整个动态控制思想已被否定。
