# ROOT 审阅：typed V2 的实际单路径接口

ROOT 已全文读191行core、266行runner、107行协议和61行peer，并对原tree 1–117的量化/叶顺序及typed model构造/initial/policy/head/advance/checkpoint重新逐行核对。恢复模型仅零张量构造与原F32复制；实际entropy显式调用前冻结完整checkpoint/layout/embedding/mask。

纯数据reader在新恢复的primary环境实际exit0，43项UTF-8字节数/SHA256/Git身份与manifest四元组均通过；没有导入、解析AST或执行候选、decoder、模型或RNG。此检查不代替真实训练和在线验收。

发布同时物化三个相同Git blob的常规依赖文件，让目录具有manifest所列完整五源闭包。它们与已冻结typed V2/codec/tree逐字相同，属于机械复用，不改原版本。新增两源457行。

10位随机带的64k/2kl/kl计数与原73叶顺序、4+d原payload、10/15/19费用逐节点一致，是在给定输入后均匀随机带及相同实际F32语义下的条件命题；单次os.urandom回执不证明均匀/IID。在线没有target、质量/CE计算或参数训练，最终四输出引用已保存文件，不重生成。

真实训练checkpoint、自然bank输入身份与硬父监督尚未提供，P0–P6均未执行；本提交不触发任何科学或推理作业。若并入训练，256KiB子额必须预留于原96MiB内，不能扩大原总额。部署接受字段仍false。
