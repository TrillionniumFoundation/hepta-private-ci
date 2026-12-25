# Dream 初态提取：严格原字节的窄候选

本包把已审的 45 行差异冻结为可重建源文件，没有改动官方 frozen 原件。没有模型 import、AST、checkpoint、训练或推理执行。

## 固定身份

原件 modeling_dream.py 为 49,966 B，SHA256 5c7d77b42d71f889b734997d1dc67a47291effd81eaaf6f3c883336939b6efde。隔离候选为 50,506 B，SHA256 e22bf7e8926703b05169a8b55af3f744fe541cd2c0614c2229759beeb5c1f56c。完整候选位于相邻 candidate_v1/modeling_dream.py，已经完整读回；它没有被执行。

Git 只需本包六个小文件。SOURCE_BINDINGS 指向官方原件及 ba1f 已保存的同 SHA 备用来源；应用器仍只读固定原路径，不自动切换来源。完整 50 KB 候选无需重复推送。

## 唯一语义改动

把 generate 中原 17 行文本/audio 联合 embedding 构造原样提取为 encode_generation_initial_v1；generate 在同一位置调用该方法。新增方法没有 no_grad 装饰，继承调用者 autograd 模式；原 generate 的 @torch.no_grad()、signature、position_ids/attention_mask 的 pop、inputs_embeds 拒绝门和随后 diffusion_generate 的全部参数/顺序均保留。原 forward、采样算法、训练损失和权重不变。

逐字提取保证的是这个固定类、未覆盖新 helper 的调用路径。若外部子类或 monkeypatch 覆盖同名新方法，需要单独审查，不能声称任意动态替换仍等价。输入 alias、audio 长度/索引、dtype/device、RNG/缓存/调度仍服从原调用合同；这里只暴露输入 embedding，不证明它已经是满足 Markov 条件的完整 NDU 状态。

本包不接入新 sampler、策略 owner、HJB/BSDE 或训练控制器。将来控制初态还须包含任务/完成状态、资源、模型/模式与影响条件律的可观察执行状态；不能把一个 embedding 张量直接宣称为最优组合策略。

## 严格应用器

apply_once.py 先核固定 Python 和原文件全 SHA，再核补丁 2,966 B / 1e2f6552593ed62e961b2753324ee89aaccc72c5af8edc531e148cb39fc4fa1f。解析器只接受这一个文件、两个精确位置的 unified hunks，逐行核上下文、删除字节、旧/新行数、45 个增删行；没有 fuzz、模糊匹配或其他目标。候选完整 SHA 必须等于上述固定值。

仅在全字节生成后 create-only 新 owned 结果根，写候选、完整读回，再读原件和补丁确认未变。RESULT/MANIFEST 写完后全文读回，目录 fsync，核最终三个文件集合，flush stdout 后再检查期限。主错误和 close 错误分别保留，不覆盖原件、不自动重试。

REQUEST_TEMPLATE 仅供 Root 后续一次源级物化资格：60s / 256MiB / CPU100，内部 50s；最多 16 个整文件读、16MiB 返回读取、128KiB 写入。固定 Python 两次完整 SHA 包含在读取账本内。当前该请求没有运行，没有资格通过声明；实际 H0 与完整产物读回由 Root 决定是否成立。
