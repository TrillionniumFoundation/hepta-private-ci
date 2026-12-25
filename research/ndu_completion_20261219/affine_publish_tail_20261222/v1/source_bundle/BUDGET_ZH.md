# Publish-tail：一次有限资格的费用与失败范围

## 固定计算与来源

只使用既存 d3 编译器、同一 35,798 字节 image、原六件实际输入及既存 Z3 4.15.4；不编译、不调用 Native、不运行神经模型、不重放旧 solver 查询。
新 Python 为 8 件：6 个 checker 模块、资格案例和薄入口。独立原 IO 与 10 个旧 checker 模块共 11 件，逐件完整原字节读取后加载，末尾再读。
原 buffer R4 的 39 件输出每遍 619,419 字节；首末共 78 次读取、1,238,838 返回字节。每件 extent+1 的 EOF 预留使共预留 1,238,916 字节。
读取 adapter 收到 evidence consumer 的 bytes+1 额度后传给原 IO 的 payload cap 为 bytes；不会把同一 sentinel 再算作可返回 payload。
原完整 H 报告只作已保存来源。新来源检查不冒称重新观察旧 H；完整查询和独立结果原件均被消费。

## 局部机器模型

固定窗口 [8160,8323)，163 字节、24 条指令，唯一 CALL 为 8264→10329，返回到 code_base+8269。
正常模型和三个指定 mutant 共 4 遍，96 个指令步、4 次条件 callee 摘要。
正常完整公式构造的计数是 57 个 load8 / 50 个 store8，亦即 456 个 byte Select / 400 个 byte Store；含 5 个初始 frame 字约束和 2 个规范 Store8。
模型先增计数再检查，局部硬帽 runs=4、steps=96、summaries=4、每类 word=128、每类 byte=1024。
每条查询仍用原 28 个 caller 假设加 1 个目标，共 29 个断言。没有因前一查询成功而补入新 SMT 假设。
原 f3 的 20 个前提、正常域和 5 个后续读取的 private-stack 分离均是本次待证目标，不由调用者默许。

## 查询、时间与存储

一次固定资格：13 例；9 次实际 Solver.check，预期 4 SAT + 5 UNSAT。T10–T13 不新增 solver 检查。
原 query_once 逐断言核 solver.assertions，保存实际 solver.sexpr 与单独结果；本轮不引入其他 SMT simplify/parser/check 调用。
每次请求 timeout≤20,000 ms；整个证明过程≤60 秒，包括来源、旧证据、公式构造和末尾核验。
外层原 IO checkpoint 为 160 秒；H 为 180 秒、512 MiB、CPU 100%。这些是拒绝上限，不是保证可以求解完的性能结论。
query 文件每件≤1 MiB；原 QueryFiles 累计≤18 MiB、≤40 件。正常本次仅写 18 个 query/result 文件。
三件元数据各≤2 MiB；正常完整结果为 21 件，最坏文件尺寸和≤24 MiB，低于原 final 32 MiB / 64 件门。
元数据写失败、UNKNOWN、超时、来源变化和任一 counterfixture 意外通过均非零；保存已有 prefix，不能把未运行例补为通过。
只有实际整数 exit 0、完整持久终态、stdout/stderr 双 EOF，并完整核收 21 件原件，才可报告本次有限资格通过。

## 读取额度分界

原 IO 累计 read_reserved≤256 MiB。每次先按实际稳定文件 extent+1 预留，再读取并计返回字节。
1080 个 compiler 源各读两遍；每遍原 payload 帽 80 MiB，另有原 IO 每文件 EOF 预留，共≤160 MiB+2160。
新 freeze≤32 KiB、新来源最多 32 件且每件≤64 KiB；继承 11 件总字节固定，六实际输入总 305,440 字节。
其余正常上界包含：两遍新/旧源码和 selection、旧 39 件两遍、18 个新 query/result 的独立 custody 读取、20/21 件两轮完整库存。
即使按上述单项帽组合，原 IO 预留界仍小于 256 MiB；不是把每项各自给 256 MiB。
proof.source_identity 每遍 payload≤5 MiB、existing≤128+extension16 件；两遍分别完整读源。
solver_identity 每遍 binding≤4 MiB且≤64 文件、library≤128 MiB；两遍完整读取。
这些 independent identity 读没有并入原 IO 实际计数；receipt 明确 identity_read_actual_bytes_measured=false，不补造实测字节。
原 IO 256 MiB 加两遍 (5+4+128) MiB、各 EOF sentinel 和一次 19,059 字节 bootstrap，低于 576 MiB 的组合显式读取预留界。
普通 Python 导入和操作系统内存读取不伪装成上述显式文件账本。H 的内存/时间限制仍独立适用。

## 故障保留

复用原 create-only output、close/fsync、主错与 cleanup 分离及 stdout 后 checkpoint。
旧 IO bootstrap 失败时仅能写受限 emergency RESULT；不能虚构 query 完整清单。
有 proof prefix 时先保存 PUBLISH_TAIL_PROOF，再作源码、编译器和实际输入末尾核验。
新证明未完成则其余例为 not_run；原 buffer 证明虽已实际成功，也不能替本次局部 tail 查询填入成功。
完整尾段只证所列条件下的 observable bytes/返回；整 f0/affine、当前 loader/caller 到达性、hardware ISA、atomic publication 和生产采用仍为 false。
