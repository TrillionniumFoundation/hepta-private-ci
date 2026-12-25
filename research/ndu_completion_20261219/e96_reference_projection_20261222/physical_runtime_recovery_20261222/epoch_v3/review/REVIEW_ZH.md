# D3 新物理运行库资格：独立源码差分审阅

## 结论与读取范围

限定本次源码范围未发现确定阻断。D3 将新的 C4 只读验证 H0 作为资格前件，同时保存 C3 实际 H1／pip0 和 C2 创建 H0；没有继续要求或捏造 C3 作业 H0。本报告不证明 C4、D3 数值资格或真实端点已经运行通过。

完整读取 /home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/epoch_review_v3 全9件66,508 B；另完整读 D2 的 MF、核、入口和四个被改元数据共7件36,692 B，以及 C4 的 MF／IO／RECORD 核3件20,115 B。19件共123,315 B，首末全文／SHA／文件版本相同；READ_IDENTITIES.json 给出所有精确路径。未新读任何活动输出、真实 VENV／档案内容、703运行库实物或未来 C4/D3 结果。

审阅为固定源读取、人工语义检查和 JavaScript 精确文本重建；0 candidate import、AST、parser、ZIP、数值资格、模型、AD、LP、H、安装、provider、Git 写入。旧完整 D2／C4 审阅只在逐字未变范围复用。

## 差分与身份

SOURCE_MANIFEST.json：987 B，SHA256 4463d4d1b3f53ac05c7b71fb767b550d0c371b78cd1a0a5417ca96d9ae82bf1b。

| 核心 | bytes | SHA256 | 核对 |
|---|---:|---|---|
| epoch_runtime.py | 11389 | 2dfa149a0f7fcc2cce54579bca6696c5985c769b8beadd170fe1ab0008b9ccb3 | 与 D2 全文相同 |
| qualify_runtime_epoch.py | 14991 | 854579d0dd7455314c038d54aabb986412894b34c5bf368b9b99822fd85146d3 | 5 hunks，+38/−32 |

包内 REVISION_03.patch 29,018 B／69c9d02d985875ab4c7a41073df10ff5df0d9fef338bf02f05d7d85f258b180f 对五文件逐 hunk 重建相等：总9 hunks、+76/−60。入口从 records=module 之后的实际运行链与 D2 全文相同。C4 IO 10,716 B／5ab57994537d3296cd72e6f265ac60d8a6724146ce757f469811a34c33650474、RECORD 7,867 B／a907d473724ec341e406e07c9dbe2305a12e89dcab5a52dc9aef8852fb1f1721 和 MF 1,532 B／1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03 均与本轮 C4 已审全文相同。

## 三阶段来源门

新 AUTH 精确绑定 epoch_review_v3 MF、固定 owned root、新 EPOCH_V3_AUTHORIZATION.json 和 key 尾 v3；模板的 actual=false、空 SHA/H/files 不会放行。程序仅从已核字节编译 C4 IO／RECORD 与本包 epoch_runtime，源／依赖全文进入最后原件复核。

verification_H 必须是8键、整数退出0、完整持久终态／双 EOF。verification_files 必须恰为 C4 的 RESULT、MANIFEST、INSTALLED_FILES、RECORD_CHECK 四件，逐件完整 SHA／bytes，并要求 MF 精确集合接合。C4 RESULT 须是 verify_install、passed=true、无首错／cleanup／denied_effects，且源 MF 正确、installation_calls=package_imports=0、runtime_qualification_completed=false。

另核固定 C2 创建 H0/source；C3 prior_install_H 则明确整数退出1，固定 job 1a2aa2609eb-d253-20c3e／digest 6e212f5628984ec32596f2269c3b1113468d22d5edd3e402949498c5e7fca070、原源 MF、outer_exit_code=1、pip_return_code=0、one_wheel_RECORD。新结果分别保存 verification_H/files/source 与 prior_install_H/files/source，未混写成功和失败阶段。

C4 的 complete RECORD_CHECK 必须 passed 且包含11分发；installed_files 和 record_check 的结果内 pin 要与实际 AUTH 原件相同。D3 不再沿 D2 的六件 install-v3 成功集合读取。C3 pip report／requirements 来源由 C4 的固定完整链承担；D3 本轮读取范围不冒充重新独立审其原始全文。

## 保留的运行库与有限资格

完整当前 VENV SHA／自然库存必须等于 C4 INSTALLED_FILES／installed_metadata；全部12原始档案和每个已安装文件进入首末全 SHA 复核。C4 的目录 entries 是其实际初始库存，D3 没有补造旧 C3 缺失的 installed_metadata。

epoch_runtime 全文不变：14个关键文件保持原字节，其中新 pyvenv.cfg 取当前已验证安装表；703表的692系统项保留原路径，11 NumPy RNG 成员映射到同一新 SITE。原 target／软链链完整绑定，新自然 inode、nlink、mode、uid/gid、纳秒时间另记录；不重造旧 hardlink，也不沿用旧 libc10 恢复 H。

标准库 .py/.so 实际集合与声明系统项加11 RNG 项相等，未知目录链接／不可读目录拒绝；文件型 sys.modules 必须落在全安装、固定标准库或明确源码集合。torch.classes／torch.ops 仍是精确类型／名称／sentinel／三方对象身份例外；无文件模块逐名记录，不伪造文件路径。

八个原 binary64 字经过 NumPy→Torch→NumPy 原字节复制往返；另一个 CPU/F64 2×2 linear 固定输出 [2.75,5.75]。原9例和54 API 的 attempted／returned 逐操作账不变；仅1个合成 linear／4 MAC，研究模型／AD／LP／reverse 为0。这些是原预声明的有限资格，不是任意 IEEE 算法、全模型或硬件正确性证明。

固定线程1/1、FE_TONEAREST、grad开启／inference关闭和显式 import path 初末检查保留。只有来源门通过后才 import NumPy／Torch；本审没有执行其中任一调用。

## 预算、写域与终态

H300 s／work240 s／final280 s、1 GiB、CPU100 不变。读取预约4 GiB／131072调用／65536打开；根据真实 installed／archives／703／source pins 在全量读取前预算初末工作，超帽失败。bootstrap 单次10717 B 单列。导入器内部 I/O 不被伪装成显式 Files 账本。

输出只在 create-only epoch_v3；累计64 MiB／16件、恢复根4 GiB／65536 entries。正常五件为 RUNTIME_EPOCH、RUNTIME_EXTRA、LOADED_MODULES、RESULT、MANIFEST。新入口沿 C4 Stage 完整原件末读、结果pin／精确库存、stdout 后 deadline，并在父类 finish 后再次核 profile 自然 metadata／软链和同一截止。

Epoch 自行初始化 stage，未调用 C4 限定 verify_install 的 Stage.__init__；因此没有阶段名必拒绝。其输出预预约、异常首错、close 清理、迟到 POST_FINAL_RUNTIME_FAILED／H非零保持。先写出的 RESULT 不能替代最终 H。

Python 可见写域只允许新输出；网络／子进程被拒绝，旧允许被捕获的环境探测仍记录，任何被压下的文件修改拒绝不得成功。无 pip、安装或 VENV 写许可。此处不外推为额外 OS 级沙箱。

## 后继边界

D3 AUTH 中 C4 实际 H／原件仍为空；本审不据此产生未来成功数据。Root 须先闭合真实 C4，再唯一派发 D3，保留原各次失败和费用。后继端点必须消费 D3 实际五件／H、新14／703 profile 和完整来源，不可用旧字值资格或本报告替代物理运行库资格；三种子、24槽、first-feasible、原五门仍留给后继独立准入。
