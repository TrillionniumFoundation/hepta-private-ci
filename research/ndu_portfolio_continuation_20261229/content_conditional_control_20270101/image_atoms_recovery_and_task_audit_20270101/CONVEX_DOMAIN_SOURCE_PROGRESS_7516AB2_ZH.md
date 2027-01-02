# 固定7516的凸域研究进度核读

固定提交7516ab2b0caf42b53957974556ba3da2b27caab9；目录research/wsp_checkpoint_bridge_20261229_c072/ndu_reconstruction_convex_domain。递归inventory为40文件，本次全文核读三个诊断源共27,713B，核协议、source manifest、原RESULT/progress/summary及结果说明，读取父目录相关方法状态与源绑定。inventory不是40件逐行全审，未以当前main替代固定提交。

## 实际完成的是输出点诊断

原四臂original_mean/original_ndu/context_mean/context_ndu，各有image/speech×FINAL validation/test，共16缓存。原结果COMPLETED_CACHE_DIAGNOSTIC，exit0；程序内wall2.974201646秒、CPU2.863967173秒。本次没有重新执行。

| 模态 | 有效坐标 | 充分盒内 | 精确负括号 | 全坐标盒内配置样本 |
| --- | ---: | ---: | ---: | ---: |
| image | 401408 | 141548 | 18712 | 0/512 |
| speech | 1483292 | 1483292 | 0 | 512/512 |

共1,884,700有效坐标，speech排除613,860个padding配置坐标，无零括号或饱和点。512是四臂×128已暴露输入的配置样本数，不是512个独立样本。speech最小精确括号约0.8172350801。

本次重聚合保存的16×64行统计，与逐缓存及总体一致；16条progress与RESULT逐项一致，三个源SHA/bytes匹配，68项原文件before/after身份记录相同。这是只读回执复核，未重读私有张量或重算曲率。

## 源与原件pins

| 文件 | Git blob | SHA256 |
| --- | --- | --- |
| diagnose_cached_domain.py | 303906ac91b0e629ee7d6b1292535d6e4524a0c7 | 77eaf8f1c35de08d0ec0932963e337c28b244db3314a6c709899a55d4fb651fe |
| cache_io.py | 7bf0d48865baf1c754a733245b1e3e17293945d8 | 7f1d679ab18f382f48f4c1386f29df21134de1235243f029eb73ec60e1ec7939 |
| cache_math.py | 357313842907d7b09476f2201c346470360dff28 | 5f3725e01b6ec0e0480fdca7a18eab598fdeaa736d2128528cfe07ae8a822894 |
| PROTOCOL.declared.public.json | df5832b97e4771ee637e99137ef169c0299d14b0 | 3e2710bdc9f770ece6dde4bd0a29b1ec51bd4290bfe8e158f957a82903fe2615 |
| RESULT.public.json | 90187ebf5fcaf5c64bb435835a1d6a451f12b956 | b9b1e632744a05f6db448c93c66fb80a1093424b21c4b0ca4e855bed98f4b4f4 |

RESULT原件908890B。历史33源来自82655405824dbd8bd56d55fd86ae0d11ae35d849，freeze SHA d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee。

## 尚未闭合的具体项

原工件没有四臂TRAIN重建；六键缓存仅reconstruction/per_example_mse/continuation/lengths/rows/generation，没有hidden或preactivation logit。RESULT.original_latent_logits_recovered=false。diagnose_cached_domain.py 74–87明确新模型/根/优化器/候选均0；122–159仅加载输出并统计。cache_io.py 135–160核六键/代际/行序/FP64/mask，cache_math.py 48–57核输出和目标的精确括号，没有训练hidden提取或参数求解路径。

父目录NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md（blob b3083bfad6b1954ce9d0c77526e5740cb694058b）第5节明确原tanh/MSE凸域理论没有运行solver，也没有给同一SOCP或闭式解；atanh线性最小二乘是另一个目标。NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md（blob3f0b3b187573bc72d979332679c9232554e56ef5）已有仿射条件下的SOCP/KKT/差距界，但新solver/模型/训练/写入均0。不能混入Laya另一套直接法的执行。

sharp box、tanh凸域、仿射SOCP已经存在，无需重做。真正未完成的是绑定训练表示、原目标、可行参数域和数值资格的实际solver/最优性结果。开发输出点在盒内不能推出整个共享参数域凸、TRAIN覆盖或质量改善。本判断限于上述已读固定目录及其声明引用。

## 后续材料不能回填历史状态

后续e470已保留三split真实hidden64及row/input/checkpoint/source metadata；来自decoder[1] hook，属于末有效帧状态后的表示，非逐帧轨迹。它解决后续head子问题的表示访问条件，却未产生原tanh/MSE/NDU最优头，实际rank8仍选silence。

同一原826554日志另有训练初始逐例image loss/continuation；这与TRAIN reconstruction缺失不矛盾。新恢复记录是原事件字节，未补造图像/hidden/logit。旧Torch归约与e470 NumPy归约有未闭合的数值桥，不能把旧law代换当前未保存law。
