# B36 纯元数据验收合同

VERIFY_METADATA.js 只处理已经正常 Git 读取的 JSON、源码字符串、UTF-8 字节身份和集合。Rust/Python 原源作为不执行的文本；没有 import、AST、编译、科学算法、模型、随机、H 或 Git ref。函数参数为 data 与既有 pinText 普通文件完整性 helper；helper 原 Git 1fbd35d69d8e24fd9fa5d09de2212a68bf77990a，完整正文随 METADATA_HASH_HELPER.js 保留。

data.inputs 是名称到 {content,bytes,sha256,git_blob} 的外部固定元数据映射；data.sources 是 50 个原路径到完整源字符串及同样身份的映射；data.docs 是本包已 normal create/full-fetch 的正文与身份/状态。METADATA_INPUTS.json 列出本次绑定的固定针与被检文档；验证结果另存 actual，不能自证自己。

实际检查包括：50 源与固定树/菜单一致；完整102段从1行连续覆盖至EOF；2个真实拒绝零信用且精确替代；snapshot 原 notes/ledger 保持；1743候选继承与1643正式子集、50唯一新增；未决类别不强行分配；DD25四文件变更与150同blob候选；next50未读/固定树匹配；两条 patch 逐hunk从原源还原 postimage；root AGENTS适用范围。所有集合检查都保持原 fixed9b849 与 DD25 版本区别。

返回通过只表示这些元数据关系在作者的正常 V8 调用中成立，不能证明语义判断、项目测试、数学科学结果、实际部署或 ROOT 接受。ROOT 必须用自己的完整接收过程作正式验收。当前本地执行器不可用记录保留，本次不制造 local exec receipt。
