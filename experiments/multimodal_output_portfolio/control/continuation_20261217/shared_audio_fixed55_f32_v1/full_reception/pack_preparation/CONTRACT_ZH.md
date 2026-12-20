# Fixed55 实际105件接收：57内容保全包 v1

1. 本包是已完成科学任务 desktop `1a291c5a0fa-774e-b2e1` 的保存数据搬运准备，不启动模型、训练、codec、DP、exp/log 或原归档源码。ROOT 是唯一正常启动者。
2. 科学结果原文仍为 COMMIT；本包只验证该已钉原文和字节，不独立重算科学结论。旧64残差任务的 UNKNOWN/HOLD 不变。
3. 输入根固定 `/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1`，只遍历其中 `run_01/` 和 `carrier/` 两个完成目录；不扫描 bank/stage/其他任务。
4. 三锚是原 science manifest、COLLECTION、carrier RECEIPT，完整 bytes/SHA 随 INPUT 固定。交叉构造105个精确名字，合35,181,602 B；拒绝额外、缺失、重复、非普通单链接文件。
5. 新105分为9件已完整接收162,473 B，36件旧完整字节可复用11,714,162 B，以及60件未接收23,304,967 B。36件仍须逐件取得本次正常 file_info 并核旧本地完整 SHA，不能称重新下载。
6. 本包只搬运未收60件；严格 size+SHA 去重得到57个内容19,994,715 B。包含3组重复：proposed/retained全checkpoint、对应layout、unit_final/preflight.stdout。
7. 每组全部原路径均实际读取完整字节并比较相等，不单凭SHA造别名。每个原路径保留其独立stat；压缩后又完整读回60件并比初始stat和SHA。
8. ZIP_STORED保存57个代表与 RECEPTION_INDEX.json 共58成员，保留每个原路径→代表映射、size/SHA；无ZIP64、comment或extra，ASCII路径，固定时间和文件模式。
9. 重建索引19,640 B，原ZIP精确投影20,022,719 B，小于32MiB。该ZIP是新增保全载体，不冒称某个旧归档的压缩字节。
10. 原ZIP逐成员完整读回CRC、size、SHA，并核完整ZIP SHA和Git blob identity。随后标准XZ LZMA2 16MiB字典/CRC64单流压缩；编码字节不预猜。
11. XZ≤32MiB；64MiB decoder memlimit、64KiB步进、严格EOF与无尾字节、有界反解原ZIP20,022,719 B并核全SHA。没有经验压缩率保证。
12. CREATE仅通过当前正常 `data_base64` 字段以 expected_version=absent 写独立源路径；PROCESS正文绑定source SHA和41,529 B stdin的完整SHA。
13. 输出只新建独立目录 `/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-missing57-preservation-20261218-v1`，原科学目录不写、不删、不重命名；目录存在即失败，不自动换目录或重试。
14. 正常H请求：desktop、原3.12解释器、120s、MemoryMax256MiB、CPUQuota100%、Nice15。只启动一个Python数据进程，无shell、子进程或网络。
15. 内层AS256MiB、CPU100/101s、NOFILE32、CORE0、FSIZE32MiB及单CPU affinity；110s工作alarm。finally停alarm后只落≤128KiB回执，仍受正常120s外层、CPU及AS限制。
16. 不声称swap=0、总主机RAM限制或超时一定完成；正常外层终态仍由ROOT单独接收。此数据进程资源与旧科学的1GiB/swap0不是同一合同。
17. 成功最多5个输出：source.original≤64KiB、INPUT.original≤128KiB、ZIP≤32MiB、XZ≤32MiB、receipt≤128KiB；应用层上界67,436,544 B，无内核目录总量quota声明。
18. 任一输入不符、IO/内存/时限错误均保留已写prefix，不重跑。目录创建前失败可只有正常stderr/stdout而无receipt；硬终止可能没有回执。
19. 只有全部原字、重复关系、CRC/XZ往返、源与三锚末次检查成功才写complete=true。receipt写失败退出2，不能当完整接收；外层成功及完整回执仍是必要条件。
20. 读取前后stat和末次完整SHA是观测性稳定检查，不声称跨全部文件原子快照。时间/CPU/RSS采样发生在回执写入之前。
21. 原已审188行STORED源 `05b8ac1d4bf7b2bfe481e9fc8cd3400770f24f03` 的10个辅助定义原字继承；9个精确literal替换正逆可复原完整新357行。
22. XZ往返借鉴已审177行 `ceb723cf42256cdf94a3b4ba6a482d885a11ea41` 的标准算法与边界，函数为本包适配，不冒称全字继承。
23. 打包器准备期间未执行、未AST、未导入源；纯字符串/JSON/hash核与已保存数据统计可以运行，均不算科学实验。
24. 完整新105收到后另做纯saved-data审验：checkpoint110词、三cp身份、全部2432000PCM/19负gain、完整路径与counts、原32κ及保存CE端点差；本打包器不替代这些审验。
