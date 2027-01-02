# Guard48 R2 完整源码与紧凑字节运输

源树：a81c44e35913a7e54afe41834b03f59c35c1b90c；source manifest：aeb5955104bc72856d48ee75ce837e8cd76bd4ca。39 个实际 payload 成员合计 641409 B；SOURCE_FREEZE 为 6995 B / 6d38c1d05b23bb529807554edba7c8c9d8cf8e236990e5e5b0fcf85098b8e7a5，绑定其余 38 件。Git 源树另附 MANIFEST.json，共 40 件；该 manifest 不是 materializer 输入，避免循环冻结。

Root 先审源码/差异/独审，再通过正常文件工具 create-only 预置 SOURCE_TRANSPORT.zlib 到 BYTE_PREPOSITION_PLAN 中的同级叶。它是 174473 B / 337a4f4eaf9fe3be5b0fe6cdd259783e80b953640fd17a8a9f73eeaf0c533dd2。解压后 JSON 862686 B / 1411e8355b0f7e85247cf63c44071f82458f339f8cbd6380c7ee169b9c16b4b8；单 frame、输出多一个字节即拒绝；原 1 MiB transport/source 两个 cap 均保持。

MATERIALIZE_REQUEST.root_only.json 是完整新 v2 字节 stage 请求，stdin 为空，唯一 argv 内含 10539 B wrapper。它逐字嵌入冻结 materializer，5 秒 decoder 成功门后最多 20 秒 materializer，Root provider25 秒；CPU15/16、AS256 MiB、1CPU 与原 stage 相同。wrapper 只解压/hash/AST/create-only/fsync/readback，不导入作者或 SDK。

随后仍需顺序完成：真实 Node 身份、新 generation admission、一次 author 源生成且 Core 等于原 R1 的 331253 B/2991c75c…ae26d、派生 Core 静审和真实外部退出、fresh metadata、Root 单次 qualification admission。源目录的 CONFIG_TEMPLATES 与 REQUEST_TEMPLATES 保持 false/占位；不能把字节 stage 请求当作任何科学许可。原 240/244/245 秒及 2compile/96VM/96native 不变。

本包本地只做字节组装、12 个目标 Python 的 ast.parse 和 1 个 wrapper 的 ast.parse、JSON/压缩/原字比较；没有 import 目标、调用 reference/author/SDK/VM/native。一次本地临时目录在 reconnect 后消失造成的 metadata reader exit1 已原样记入 LOCAL_STATIC_SOURCE_VALIDATION；从持久新目录恢复静态读取，没有科学重试。R1 原失败及其完整 Library package 指针保留于 history。

公开引用应区分 source-only 与后续实际记录。本包无 capability/nonce；未来完整 runner/SDK/store 记录必须私有保留，公开只用明示投影。Git refs 不由本包修改。
