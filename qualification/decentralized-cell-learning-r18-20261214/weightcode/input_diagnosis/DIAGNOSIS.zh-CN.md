# WeightCode V4 输入布局失败：原身份只读诊断

## 实际观察

原任务 cell-r18-weightcode-scan-f14e-20261214-v4 在 input_upload 后处于
RECONCILIATION_REQUIRED，模型没有 submit 事件；原生输入 owner 是
hc-76742fafbe29aada6511036c04f625792fcd3877-inputs。
本次诊断不改变这个状态。

原 dataset fosun1/hepta-input-b40f9492d8b57820f4ca40a0 的 id 14377759、
version 1、owner fosun1、private=true 和 description SHA 均与上传记录相符。
完整读取 3 页：100、100、65 个文件；第三页无 next token。远端 265 个文件的
字节数字段全部是 int，总计 37,483,649 B。

远端不含声明的 weightcode_inputs.zip（21,662,163 B）。
265 个远端 name/bytes 对恰好等于固定 ZIP 的全部内部成员，含 44,631 B 的
INPUTS.json；不是字节数字段的字符串/整数差异，也不是增加 stem 前缀。
可以确定 provider 呈现了 ZIP 内部展开布局，未保留声明的单 ZIP。
这不代表已验证所有远端内容 SHA，也不能替代 mount attestation。

REMOTE_FILES.json：84,076 B，SHA256
43494c985622abde54495c5e8c6c98c9c12806bf79c346df333b8175fbdde140。
它保留全部文件名、大小、数值类型、三页形状和规范化 JSON digest；
没有保存 signed URLs 或凭证。

## 原 guard 的正确拒绝

原 private_dataset.py SHA256
7dfe75431341e257c21d6913d68dfb7ef2267e8a1214a6d24680857087b77227。
_observe_dataset 先核身份/ACL/version，再把 ListDatasetFiles 的
seen[name]=totalBytes 与原声明比较。一个 ZIP 与 265 个内部成员确实不同，
故 INPUT_REMOTE_MANIFEST_MISMATCH 是真实布局差异。

本诊断没有修改 ledger、manifest、state、receipt、profile、router 或 auth
文件；没有将展开布局冒充原单 ZIP，没有创建 PrivateDatasetAdapter 或作
admission。原请求仍按原 identity 追踪，不能据此重放 execute、覆盖原
manifest，或把当前 265 个成员偷偷代入旧 guard。

## 只读路径

sunfo 原 CLI 没有独立 input-diagnose；input-observe 必须由 router 持真实
lease 调用，且只返回 mismatch 代码，不保留实际 seen。父代理已用原
hepta-compute inspect 合法观测一次。本诊断没有伪造 lease fd/context。

为取得被省略的文件清单，执行前冻结独立源码，复用精确固定的正常 sunfo
account selector、OAuth loader 和 KaggleTransport。仍由配置选择账户，
仍核 expected username 与账户身份。仅调用该原 dataset 的原生 GetDataset、
ListDatasetFiles 只读 action；正常 loader 内部 introspection/refresh 沿用
既有实现。诊断代码不读取或打印 credential 文件内容，不改变任何 auth
实现文件。此观测不是原 CLI receipt 的冒名替代，也不携带采用或执行权限。

read_remote_files.py SHA256
4b208f7abe443ae67e19c25adb69c52a72d717ccf1687328a6e6ecf751078802；
执行前 SOURCE_MANIFEST SHA256
14e7e69a6cb4b43ce801b37c38666e915b2bcc77596ee5e9b39ae3c3e3ee657c。
唯一远端查询 job 1a2743191ba-10ced-185d4 succeeded/exit0，
完整 durable 输出，stderr 空。后续 summary 仅读已保存结果，没有重复 RPC。

协议在查询前固定四种比较：原 ZIP、数值类型归一后的原 ZIP、inner member
map、带 stem 前缀的 inner map。实际仅 inner map 匹配；没有事后更改 gate。

## 后续运输边界

本包没有发新请求。父代理后续可另立明示的 opaque carrier 运输：
先由同一个未放宽的 private-input guard 核完整载体，再由任务解码并核回
原 ZIP SHA、INPUTS 和所有文件，保持科学程序不变。无换行标准 base64
原 ZIP 恰为 28,882,884 B；加明确 header 后仍低于现有 64 MiB 输入上限。
是否实际保留载体原字节，仍需原生回执和 mount 校验，不能只凭扩展名保证。

后续新 manifest/源码身份必须保留本次原请求和全部上传、编码、解码成本，
不修改 MAX_FILES、路径、ACL、profile 或原账本。这里没有新增训练、模型
调用、独立样本或数值复现结果。
