# 原生多噪声资格通过；四模态 B 恢复版与专用 Colab 接入

本次继续推进 encoder→Hepta 状态→递归 NDU→多输出控制。原生编译、冻结数值测试和真实 OS 管道均已实际成功；原 B 失败已完整独立核查，最小恢复版完成源码审阅与实际安装。前瞻七视频和 GPU encoder 接入继续开发。

## 多噪声 forward/VJP 的实际结果

源版本承接 `94501111074fa5753e4351a943c519966a528870`。编译 normal `1a2b716945e-d253-3cf23` 成功，三个子进程完成版本查询、worker 和测试程序编译。worker 4,442,368 B，SHA `78aba7dd40e4244a99be24082a2d7fc360ab680e1abb11b74b5c2bd13470d9a8`；测试 ELF 7,046,768 B，SHA `88e9d5d10fbd4ad9aec5ebf0feaf0a12551c835c326b0bbc2799c556c1239e50`。

资格 normal `1a2b71ad3a3-d253-3cf85` 成功。完整准入编译原件、两个 ELF 与归档后，实际运行 16 组冻结测试，以及 component/radial 各一条真实管道会话。每条会话包含 HELLO、两个新 C0_STEP context、C0_VJP、平局 MAX_SELECT、MAX_VJP 和 QUIT。

| 实际结果 | 数量 |
|---|---:|
| 冻结测试组 | 16 |
| 测试程序 / 真实管道 forward | 88 / 4 |
| 测试程序 / 真实管道成功 VJP | 17 / 4 |
| 原定步长与误差界下的 FD 比较 | 32 |
| 真实管道请求 | 14 |

独立按保存的 IEEE 词比较，最大 FD 误差/原误差界为 `851299 / 1612163125`，约 0.000528。worker 与测试 ELF 的 primal/VJP 逐词一致。平局选第一已发 context，未选分支梯度为零。

独立只读 normal `1a2b71cec85-d253-3cfca` 核验编译 43 + 资格 101 个原档成员，未再次执行候选。218,241 B、143 成员紧凑包已完整下载再核 SHA/CRC/EOF。三个 normal 的完整 stdout/stderr 分别为 361/0、321/0、402/0 B。

本结果闭合当前合成配置的原生多噪声算子与成功通信路径。完整进程故障注入、全域 IEEE 误差、生产派发、HIA 浮点原语仍各有独立实现任务。原 Q16 五个仅 `is_err`、未打印的错误字符串继续记为缺失原字。

## B 的失败与显式恢复

原 B `1a2b70297f3-d253-3ccb1` 保持 FAILED1。独立 normal `1a2b710db54-d253-3ce78` 完成 604 检查，核完 46 science + 101 control 成员、56 typed/ACK 帧和 native 前缀。两个描述符已返回，首个 payload 打开失败；8 次 named 尝试中 6 返回、2 失败，训练更新 0。native 真实启动、HELLO、abort，LINEARIZE/VJP 0。

原因是将描述符名 `private/targets/{m}.raw` 直接拼到已转运目录。v2r2 使用已核 ledger 的 destination pin，核原名、目的路径、bytes/SHA。原 A/R、Owner、kernel 和 handoff 保留旧来源，当前 B 消费器另列新来源；不重做 A。

source MF `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`，executor MF `fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b`。77 旧成员原字保留，修改 3 source + 2 executor，新增 4 source，11 数学核心不变。独立 peer 307 检查通过。实际 source-only normal `1a2b71bf714-d253-3cfaf` 成功，107 文件安装、68 AST；117 成员归档完整独读与 470 本地检查通过，0 科学执行。

新 B 仍为 2785 named、320 新硬输出、16 LINEARIZE。原 A 与失败 B 耗时从原 1200 秒共同扣除，恢复准入耗时继续计入。成功链 3887 次，计原失败后累计 3895 尝试。实际 B2 在本版本发布后由根单次启动，结果不在本次预先宣告。

## 专用 T4 与待接入环节

已实际分配并绑定 T4 endpoint `gpu-t4-s-ft-usc1a1-2fp2eprl2islm`、kernel `98b1db15-dfba-4739-894f-c8a772b071e4`。分配前后正式 inventory 为 FREE、paid units 0；无购买升级。一次真实只读探针确认 15,360 MiB 显存、2 CPU、Python3.13.18、NumPy2.4.6、Torch2.14.1+cu130、Transformers5.24.1，PyAV metadata 缺失。146 成员完整原件已核。

此为保存时点的资源与环境观察，尚未完成模型/CUDA资格。GPU接入的明确缺口是旧profile单文件128MiB，原权重1,488,915,288B；正在实现明确声明容量并绑定已有 owned runtime 的新资产与路由合同，旧profile/hashlock保留。后续一次cache元数据job暂未取得cloud终态，按同job只读恢复，不重发未知run；原成功时点与后续状态分别保存。

七视频 selector/window producer、独立回读与前瞻桥新版本继续推进。窗口选择在实际 B checkpoint/mode 固定后进行；历史 CSV/标签暴露继续披露。NDU 控制层与多噪声导数已具备可运行基础，端到端训练收益仍由四模态 B 和后续前瞻实验决定。未创建定时续研任务，失败原件与负结果保留。
