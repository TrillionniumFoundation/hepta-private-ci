# C4 verification-only 独立源码审阅

## 结论和范围

本轮限定范围内未发现确定的源码阻断。C4 是保留 C3 安装器成功／后置核验失败后的新只读核验阶段；它没有重新安装、改写 VENV 或把旧 H1 改成 H0。实际 C4 的时限、完整 RECORD 通过及终态仍须 Root 的唯一新请求证明，本报告不是这些结果。

完整读取 /home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v4 全部13件86,426 B；另在原 C3 路径完整读取 SOURCE_MANIFEST.json 和三个父 Python，共4件37,913 B。17件合计124,339 B，首末全文、SHA和文件版本均相同。READ_IDENTITIES.json 列明逐件路径与首末身份。没有本轮重新读取 C3 五件大结果、12档案或当前安装树；这些实际身份本轮来自 Root 已保存事实与被冻结的新输入常量，不扩称其独立执行复核。

审阅只使用固定源码／元数据读取、JavaScript 文本与 SHA 比较和人工控制流检查。0 候选 import、AST、ZIP解析、pip、安装、数值资格、模型、AD、LP、H、provider、Git 写入；未读取或修改工具控制侧件。

## 精确差分和固定身份

C4 SOURCE_MANIFEST.json：1,532 B，SHA256 1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03。

| 文件 | bytes | SHA256 | 相对 C3 |
|---|---:|---|---|
| recovery_install_io.py | 10716 | 5ab57994537d3296cd72e6f265ac60d8a6724146ce757f469811a34c33650474 | 4 hunks，+10/−8 |
| recovery_record_check.py | 7867 | a907d473724ec341e406e07c9dbe2305a12e89dcab5a52dc9aef8852fb1f1721 | 1 hunk，+2/−1 |
| verify_installed_runtime.py | 16783 | 77396f5554fcfceabb7e7e65c226e130f3a8a38cee084e92800b0d1cfe96714b | 2 hunks，+190/−239，相对 materialize_runtime.py |

三个候选均已从实际父全文与包内 patch 逐 hunk 精确重建，总7 hunks、+202/−248。入口两个 patch 使用同一父源坐标一次重建，未错作先后两个更新。父 MF 1213 B／52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208 与此前 C3 独审原件相同。

## RECORD 覆盖

唯一 RECORD 逻辑修改是要求路径恰为两段、第一段以 .dist-info 结尾、第二段为 RECORD，再要求唯一。原后缀选择会把 vendor 内的 RECORD 一并选成分发主记录；新选择没有从 infos 或原 RECORD 行集合中删除 vendor 内容。

完整 original RECORD 名称集合仍必须等于所有普通 wheel 成员；每个映射目标必须存在于完整 installed_files，且由同一分发的 installed RECORD 唯一认领。嵌套 vendor RECORD 走普通 payload 的 SHA256／size 检查；原主 RECORD 的空 self-entry 保留。source RECORD 与 installed RECORD 两套校验、11个固定名称／版本、完整 base+claimed 并集和无额外 pip 分发均保留。

原脚本先以 matches(pin(original), digest, size) 核其未改原文 RECORD，再仅允许固定 #!python／#!pythonw 首行替换为新 VENV/bin/python。先前已补的原脚本记录覆盖没有回退。此处审阅的是固定档案合同的源码，未声称重新解压或发现实际坏 RECORD。

## 已有失败和新输入的接合

admission 明确要求原 C3 H 的8键投影、整数 exit_code=1、完整终态／双 EOF，以及固定 job 1a2aa2609eb-d253-20c3e 和 digest 6e212f5628984ec32596f2269c3b1113468d22d5edd3e402949498c5e7fca070。五原件的完整 bytes／SHA、MF 精确集合及新 AUTH／REQUEST／BINDINGS 三处对应相同。

旧 RESULT 须是原 install schema、passed=false、pip_return_code=0、首错 ValueError/one_wheel_RECORD、无 cleanup 错误，且没有 installed_metadata／record_check。旧源 MF、原创建 H0 和原档案 H0 分别消费；新结果保存 prior_install_H、旧首错及原 wall／CPU／IO。pip0 没有被升级为原作业成功。

当前 VENV 的 files／links／bytes 必须等于真实旧 RESULT.owned_before_result 中 venv/ 前缀投影；唯一 lib64→lib 链接保留。当前目录 entries 是新初始 inventory 的测量，未从旧全根计数猜造。随后完整当前 SHA 表须等于原 INSTALLED_FILES，并在完成 RECORD 后及最终收尾检查相同自然 metadata。原 JSON 纳秒整数只由 Python 直接读取。

固定12档案沿原 complete RESULT／MF、ARTIFACT_PLAN、DEPENDENCY_LOCK 逐项加入首末全 SHA 读取。11包的旧 pip report 另核版本、requested、本地 wheel URI 和 SHA。C2 三件创建记录与原 VENV_FILES 完整 base 也保持原源、H 和档案链绑定。

## 入口、写域和失败保存

新入口仅接受 verify_install 和实际 MF／AUTH SHA；固定 Python、-I -S -B、__debug__、sys.prefix／exec_prefix 和源位置门保留。读取并编译的是已核 IO／record 字节；旧 C3 全部源也加入首末原件表。AUTH 模板的 authorization_is_actual=false 和空 source SHA 不会放行。

唯一新输出 verification_v4 以 create-only 建立；没有临时目录、pip/runpy 安装分支或科学包 import。审计钩子拒绝网络、子进程、链接／改名，Python 可见写入只允许新输出域；原 VENV、archives、旧输出不可写。成功还检查没有被压下的受禁事件、pip／NumPy／Torch 未导入。这是固定程序的 Python 可见效果约束，不是额外声称 OS 级沙箱。

Files 的预约读取、canonical/no-follow/single-link regular、完整 EOF／SHA／前后 stat、首错与 close 错误分列保持。自然 lib64 链接只在库存规则中作为明确例外，不用于绕过普通输入检查。

所有登记原件最后全 SHA 读回；成功结果之外仍执行完整输出集合、输出 SHA、库存和 deadline 检查。结果写出后及 stdout flush 后若失败，实际返回非零，尽力保留 FINALIZATION_FAILED，并注明旧 RESULT 不能代表终态成功。读、校验、close 或最终化失败没有变成可接受安装。

## 资源和资格边界

固定 H540 s、work510 s、final530 s、1 GiB、CPU100 不变；总注册读预约4 GiB／131072次／65536打开，单次读≤64 MiB。两次 bootstrap 独立声明≤98306 B。完整原件、档案、当前安装 SHA、ZIP／RECORD／脚本及最终重读进入同一 Files 账本。

新 metadata 上限64 MiB／16件、单文档32 MiB；恢复根4 GiB／65536 entries。常规输出为 INSTALLED_FILES、RECORD_CHECK、RESULT、MANIFEST 四件，最终库存须精确等于已写集合。预算耗尽须保留失败，源审不提前承诺固定实物的 wall／IO 实际余量。

C3 的失败、费用及五原件保持。C4 尚未实际通过；即使随后通过，也只证明本次完整安装字节／RECORD 验证，D3 的14关键字节、703身份、54 API 数值资格和真实物理端点仍是后续独立门，不能以本报告替代。
