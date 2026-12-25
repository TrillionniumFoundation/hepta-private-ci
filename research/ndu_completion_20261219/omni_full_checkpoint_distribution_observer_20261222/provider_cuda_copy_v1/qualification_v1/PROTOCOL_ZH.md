# 固定 CUDA 字节等同准入：有限离线资格
状态：SOURCE ONLY；未下载、未导入候选、未运行 mock、未执行模型或云。
## 冻结对象
生产仅使用 candidate_v2 的 provider_cuda_copy.py（90955b52…）和 loaded_closure.py（b9e6f633…），分别已由根发布于 f85ea1d6 / cbdb578a；资格不改两源、常量、映射规则或目录允许集合。
四个 checker 模块为 fixture_fs.py、fixture_bytes.py、qualification_cases.py、run_once.py。CASE_PLAN.json 固定 72 cases / 288 named checks = 5 接受 / 67 拒绝；任何计数、预定异常类型/规则、清理或还原失败使实际退出非零。
## 正例与合成范围
先读取完整官方 wheel：2,243,632 B、SHA256 7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548；仅通过 ZIP 字节 API 读取固定 704,288 B 的 libcudart.so.13 和 9,697 B RECORD，核完整包、两成员、99 条 RECORD 与已保存官方 receipt。
不安装 wheel、不 dlopen、不执行 ELF。官方 ELF 正例直接检验真实原字节；文件系统、stat、fd、目录链和 maps 情景均为明确合成夹具，因此成功不代表 Colab provider 路径已经匹配。
既有 a34 完整 325-member 归档清单不含该 wheel 或 ELF。FIXTURE_AVAILABILITY.json 只记录这一已检查范围，不声称扫过全机缓存。
如根授权，先执行 WHEEL_ACQUISITION_REQUEST.json 的唯一固定 URL 一次获取，60 s 内门 / 90 s H、256 MiB、100% CPU，1 GET、无 redirect/retry/fallback、至多 2,243,633 B 收到的 body。第一个超额字节拒绝；原 partial 保留。没有下载或资格授权从该文稿自动产生。
## 有限覆盖
1. 真实全包/成员绑定 1 场景；ELF header/program/section/load 范围 12 场景。
2. 官方已有闭包、全 SHA/RECORD、固定路径、父目录与文件 uid/mode/link/type、长度/hash、短读/EOF/上限、前中后变化与时限，共 41 场景。
3. maps 数量/形状/ASCII、dev/inode、区间、offset、shared/W+X、实际可执行区域要求，共 12 场景。
4. 仅从绑定 LoadedClosure AST 抽取 _provider_cuda_copy/_loaded/_provider_system/close 四个完整函数；注册与 close、错角色、别名、未登记相邻路径、close 字节变动、重复观察 stat 变化，共 6 场景。
四方法执行只用有限 FakeOS 和实际官方 body；不导入完整 LoadedClosure，不枚举本机 provider 根、不运行 torch 或原模型，也不把它称完整闭包资格。
ELF 错误结构单独送真实 parser；它们的 SHA 已不符，在生产完整路径会先被 hash 拒绝。这明确区分 parser 单元覆盖与生产分支顺序。
## 错误与恢复
每场景保存分类、真实第一异常类型/规则、全部 fake descriptor 的一次关闭尝试和 helper globals 恢复。注入 close 失败时记录仍未关闭的 fake fd；不把尝试关闭宣称成功关闭。
read 与 close 同时失败必须保留原 read 异常并保存 secondary close note。FakeOS 读取上限每场景 4,096；生产 helper 本身每文件 1,024 read 门不改。
首错、not_run、每个检查及意外 traceback 全保存；没有省略失败后重选例或自动重跑。
## 正常入口与资源
根发布资格源码并确认固定官方 wheel 获取后，填写 QUALIFICATION_FREEZE.template.json 的实际 publication/fixture gate；使用其中实测 runtime 文件与精确 9 输入角色。
直接 H 单进程 /usr/bin/python3.14 -I -S -B；内门 45 s、H 60 s、256 MiB、100% CPU，输出 2 MiB，独立 create-only qualification_run_v1，无 Owner/模型子进程。
入口先核源/解释器/标准库及 native 依赖身份，再导入四个资格模块与指定 helper；最后再次核全部原件。运行计划和父数据绝不写入。
运行结束保存 OFFICIAL_REFERENCE、RESULT、MANIFEST 与 H 原双流/实际退出。最终 fsync/stdout flush 后再检查 deadline；RESULT passed 单独不能代替 H actual0。
runtime pins 是该标准库资格进程观察到的文件集合；不声称覆盖未加载的 OS、GPU 或 Colab provider 环境。
本资格不存在输出音频、模型 inference、ABI 正确性或 weights READY 的通过主张。未来 cloud 仍必须对真实 provider 文件逐字核验所有原门。
