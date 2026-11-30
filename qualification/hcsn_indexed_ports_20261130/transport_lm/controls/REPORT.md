# WikiText-2 byte prediction with matched attention and spiking controls

Each new arm used the identical three 384-update minibatch index streams and hashed validation/test panels as the original transport language experiment. The model fit used 196,608 byte targets per seed. The results are on 128 separately drawn test windows; window intervals below condition on the three observed training seeds. See PROTOCOL.md and compare_lm.py for the reproducible procedure. CPU and native ROCm were evaluated separately; reported times include fitting alone.

|Arm|Parameters|CPU test bits/byte|ROCm test bits/byte|CPU fit seconds|ROCm fit seconds|
|---|---:|---:|---:|---:|---:|
|prices|19200|3.75408|3.75399|6.015|1.928|
|moments|19200|3.66163|3.66159|5.034|1.866|
|static|19200|3.65927|3.65934|2.534|1.056|
|attention|34304|3.53031|3.53031|1.908|1.913|
|attention20|19172|3.62232|3.62232|1.361|2.353|
|hard_lif|19200|3.77079|3.76441|1.508|4.661|
|residual_lif|19200|3.71116|3.70897|1.940|5.422|

Paired CPU differences (new control minus prices) were −0.13177 bits/byte for parameter-matched attention, +0.01671 for hard LIF and −0.04293 for the continuous membrane-residual LIF. The 95% paired window intervals conditional on the training seeds were [−0.15343, −0.10964], [+0.00001, +0.03339] and [−0.06091, −0.02551]. One of the three training seeds favoured hard LIF. None of the models collapsed to identical activations in either layer. Hard LIF held validation mean firing rates of 0.305–0.313 in layer 1 and 0.425–0.462 in layer 2 across seeds; layer 2 had 0–3 individually silent coordinates. Layerwise average effective ranks were 12.59/11.38 for prices, 16.75/15.25 for hard LIF, and 15.18/14.16 for residual LIF. Lower bits/byte is better.

CPU and GPU trials are compressed losslessly, including held-window errors and layer diagnostics. The two ZIP files contain the 18 trained control checkpoints. receipt.json records their digests. comparison.json also includes score, timing, paired and layer summaries for the four older arms. The old large attention arm has 34,304 parameters. Conditional intervals do not quantify retraining variability or changes of corpus and length.
