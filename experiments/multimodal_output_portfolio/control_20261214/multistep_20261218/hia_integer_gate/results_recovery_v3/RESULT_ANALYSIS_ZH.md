# HIA 整数动作门 v3：源码先发布的新实验通过

本次在 GitHub 源提交 `20efc84248f57f533dd6378f31d2bb8c865b46c8` 已可取回后，
逐字节核对全部8份冻结文件，再执行直接原生/VM/独立参考三方比较。
11796组输入、各11796次调用全部一致。没有重新训练，未改原 science/RESULTS。

| 观察项 | 本次新结果 |
|---|---:|
| 原生共享 ELF 实际调用 | 11,796 |
| HIA 公开 VM 调用 | 11,796 |
| 独立 Python 参考调用 | 11,796 |
| 不一致 | 0 |
| 明确 invalid（budget<1） | 5,076 |
| 强制 emit | 2,938 |
| 合法五动作排序 | 3,782 |
| 每次 VM ticks | 27 |

输出动作0/1/2/3/4出现4242/879/660/518/421次。invalid=4294967295出现5076次。
输入包括全套三值分数排列、i32极值排列以及固定SHA256生成的全宽整数。
第七参数是 video 的分数；原生栈参数、最高动作索引、所有并列顺序和资源覆盖均被实际调用。

## 实际生产和执行链

公开 HIA Core v9 源为一个基本块和25个 const/compare/select 操作。以固定 Hepta
`e38e998b0a7c3cccc546a2867706134036081ccd` 的 `verify_core` / `build_core`
明确选择 `native` 后端，直接产生 x86-64 ELF 对象；GNU ld 2.44仅负责链接。
ctypes实际加载共享 ELF 并调用导出函数。没有Rust bridge、C/LLVM代码生成或外部汇编器。

机器码正文1268字节，对象2056字节，共享ELF13720字节。本次整体82.24秒只是复现成本记录，
不构成性能比较。构建回执保持原始 `native_execution_qualified=false`，因为构建本身
不声称执行；本次实际执行的有限一致性证据另外记入 RESULTS.json。

源/接口的正确性理由是：严格大于才更新当前最大值和索引，因此归纳保持最早最大值；
随后覆盖h=0和budget=1，最后覆盖budget<1为invalid，确保不可行优先。返回哨兵与0..4不相交。
源码推导与有限测试不能被提升为整个后端的全输入 refinement 证明。

## 产物身份与复现证据

- 源程序SHA256：`0b9c4ad4be27266648c44dba052ebaa5cef0979afea6a6cf71eba57bde0ad1ea`。
- Canonical Core：`175be600c5f75e8c3de2506078ae323aa7576a09c4c63bd7a847a99907204a42`。
- 对象：`f989076d32c2591ce52e66d57bff5ce8016f86e74bd03ff8441b1804e980bdff`。
- 共享ELF：`f1ca847df38ff0ee546bd45dcdf5ee800758348e64f938fa317acba2f0860039`。
- 逐样本gzip：`58ddec354e42a923d91cd6eeea7a42665ccb61b0a1c2c0290a66441bb66d54fa`。
- 解压后的JSONL：`c47c4f03363f299f0d3fe5e25215db4216085bb333f8af17621bcfe56f9b1e75`。

完整构建/链接器命令与身份在 build_receipts.json；每例输入和三方返回在
case_observations.jsonl.gz；对象及共享ELF的精确字节以 .hex 无损保留。
SOURCE_PUBLICATION_VERIFIED.json记录取回的源提交、路径及八份文件的逐字节验证身份。

旧工作区发生空间耗尽后消失，v1/v2原始包未能持久化。本目录是新冻结、新源码发布之后的
实际重跑，不是找回旧数据。PRELOSS_OBSERVATION.json保留的旧工具观察与本次新证据分开。

## 可用范围

门输入的五个i32是actor排序分数，不是NDU Q或continuation utility。预算只实现一单位
非终止动作成本和一单位emit保留；调用者必须保证准确的机器整数类型。
这证明当前公开HIA后端能实现该有限资源/动作边界，没有把MLP、tanh、exp/log、递归CE、
训练或完整NDU solver原生化。当前还没有连接任何真实多模态生成器。
浮点actor到整数排序的接口，需要独立冻结、绑定actor与本ELF身份后另行验证。
