# 最小来源差异
原 core18 件不变，已发表 57b450c3dfd377ddb297fe86beb2c412e091e13f。
本包 6 Python：入口、原 IO 独立 profile、saved calls、proof stream、真实矩阵 caller、有限资格。
run_vertex_lp.py 的 bootstrap 和 Metadata 来自已执行 run_mac_vertices.py v2 原字节；source 仅把平面名称规则换成固定 manifest 的安全相对路径，以接 core 的 references/ 原件。
原入口 H0/MAC 回执不重放；新 stage root/key、AUTH、预算及结果 schema 全部显式独立。
vertex_matrix_io.py 从 driver_review_v2/e96_input_io.py 派生：去掉不用的 flatten；need 来源改为新 core；4MiB/64MiB/66 改为32MiB/128MiB/32。
同文件每次 os.read 预约剩余总字节；JSON 上限由150000B改1MiB以读实际767249B RESULT；保存gzip重放接受首读immutable bytes。
Lines 的单行128KiB改1MiB；每流128MiB加单独1B EOF哨兵，最多12流；保留首错/close/finally计时语义。
e96_io.py 原件不变，直接复用其 JSON/gzip Sink、184MiB data/64MiB文件/16MiB行与 close 语义。
vertex_lp_output.py 只为 CHECK_PRODUCTS.jsonl.gz 声明256MiB raw上限；其他事件流继续32MiB，压缩总量和最终192MiB/64件不变。
proposal保存并全量读回后才送独立checker；checker完整products单独流化，header记录唯一连续区间，最终MANIFEST绑定整流。
没有添加控制进程、依赖安装、网络、F64形成、模型、AD、NPZ或旧测试调用。原margin_simplex.solve不调用。
qualification完全不打开实际矩阵；actual只有独立Root AUTH和此前真实同源资格H0/RESULT通过才准入。
7故障的费用保存，global timeout不得当期望拒绝；原任何失败/未知key不触碰。

## revision_02：仅封住注册乘法溢出负例
保留未执行 v1；原负例直接 checked 大整数，没有覆盖 operation 的 attempted/returned 契约。
新例用两个合法返回范围内的已 checked 生成值，经 work.mul 触发原32768返回上限，再读回失败原件核 attempted=1、returned=0、max=32769、checked_values=3、未完。
生成因子不是外部输入记录，不放宽16384-bit原始矩阵解析门。25结果/43API/所有时间和资源帽保持。
新source目录、两阶段独占root和key均为v2；没有执行或重放v1。
