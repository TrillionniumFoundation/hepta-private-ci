# Fresh root-exposure 整合源码自审

本报告绑定 frozen MF `89d4f4c069b0ce716b0605dffe7f2a456b03d30832335204298b05f4ec3f2e6f`。这是作者的跨文件接线检查；没有把它记作 fresh 包的独立 peer。新 producer、reader、经验梯度资格、root批准均为空。

## 数学正文的真实阅读范围

以下九份最终2b573正文已全文静读，未因完整复制或AST而将其余数学active记作全文审阅。root继续负责 law/risk/DAG 和独立数值验收的主审。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| dg_algebra.py | 5170 | 0047e4b0269089f2034587a67257d72f138b9aff95ddabd1b5863555bfc073d4 |
| dg_contract.py | 1445 | c49c39b0b3bd46010b239b62d97b7d2e6374fca6b1c6175967d7235905564a43 |
| dg_ds_bridge.py | 6595 | 453881d9414636ea764c74e84cda163cf76ed9660be5e2e71bcff236874b52e2 |
| dg_live_vjp.py | 15278 | 3efa80376ba143008955cc6fc1a1e588aec45f5a0535a8a4170ee120b4fe0cbf |
| dg_physics_jvp.py | 5112 | 49073284c8a1cbe3fcc8df3aa17d50d0b17b6add26e77eab1c3928ee6c9f92dc |
| dg_projection.py | 6506 | a91a89a7e311bed1fbc19f44798291fd61dd1b9c6f186121d1ea8b38408c21b9 |
| dg_root_jvp.py | 7623 | a58981e029fffd7db9e546a8dd678064e7a82d3b28f7a411ccab883803bb4ce9 |
| dgr_main.py | 6881 | 3be65340469f53aa309b2426a6877d125b681d9e9a8303232e62c73ccf74c8cf |
| dgr_physics_source.py | 4584 | 6b83dc1cb650a67c127ae24657dcfbbc9b31b382af58c1a503591fb4a3493642 |

对应 fresh Row/tape/saved 调用边界的完整文件 pins 在 FRESH_GRADIENT_MATH_READSET.json，共14件。其余79份自身active在 ACTIVE_SOURCE_VIEW 中全文可读；全部21份数学 source/ 下模块为2b573原字，完整数学包82件保留其另外5份活跃载体/入口。

## 确认的执行边界

一次新完整forward同时提供422动态节点/416分支、ordinary回归和新方向资格；不需要先运行217ade。固定策略预先声明100个可达节点、96个真实live ActiveStep，剩余320分支仍完整前向。目标释放不参与选择该策略。全部live由原owner一次反向并关闭。

一次 dg_algebra.calculate 内含一对 scalar forward/reverse及4方向，不先另做一对。其exposures为空；live实际返回后的96份exposure单独保存，分别调用原E.forward/jvp/vjp，再由独立dgr_main.exposure逐条核验。12次新增原词law构造（bridge6+calculate6）和26,624次物理切线tick均明确列计。

96动态ActiveStep、384 candidate、96 active-readout、96 trace、24 kernel、6 current-law readout、2 initial、2 input，以及一次8输出共享W mixed J+fixedμU反向，均有完整原request/return/ACK来源。原native仍18commands/8contexts，不冒称新增host反向是native零计算。

四方向的经验阈值是绝对2^-18、相对2^-8；零seed或不一致完整保存HOLD，没有参数更新。没有证明hard codec/IEEE导数、原语统一误差或全质量非零梯度。

原CALL额外/SCALE错误草稿及最终精确修正一并来源保全；saved还规划执行独立AST系数关系及两个负例，只检查这一源关系，不将它扩大为完整物理JVP误差证明。此作者阶段没有运行该检查器。

## 安装、资源和收尾

18个正式normal：八份512KiB分片＋一次install＋九个metadata/producer/reader步骤。最大完整stdin705,240B。安装600+120/720秒、normal780秒；science与saved均14400+1800/16200秒、normal16500秒，AS8GiB/normal10GiB、一CPU。全source ZIP11,947,373B，展开11,735,549B。

原48GiB evidence、44GiB raw、2GiB metadata、51GiB双片logical ZIP及非退款写入/全source关闭保持。新额外数学sidecars在原metadata总帽内；没有隐瞒失败prefix、重试、裁图或降低全字门。资源门是失败上限，不是运行成功或容量充分性保证。

根新观察的旧DS D-state/逐blob fsync成本保留为下一性能研究问题；本冻结版未改旧storage语义，不声称该观察证明卡死，也未以它预填fresh完成。

## 验证记录

1,239项静态元数据关系、349 Python AST、999-member sourceZIP逐字/CRC/EOF以及八分片重组检查完成。836份217父payload中779全字相同、57变更，全部旧preimage保全；PARENT_DELTA自身after由最终MF绑定，并另交完整SELF_DIFF。源物理地址、ROOT_REVIEW flags和actual状态独立。

没有项目函数、模型、数学实验、reader、H或Git执行；旧217、DS bfd325、7787、e322均未改。数学/源的条件准入必须再由root独立完成。
