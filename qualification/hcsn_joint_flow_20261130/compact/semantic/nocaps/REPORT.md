# One-caption COCO edits on noCaps/Open Images out-domain photos

We evaluated 512 photographs carrying the official noCaps JSON's out-domain label, with 10 human-written captions each. A fixed COCO model received one image and one caption for each of 128 requests, with no gradient training or noCaps calibration. The 1,152 other captions for these images were hidden from the scorer by storing ownership in a separate file. Alternative-caption R@5 rose from 2.60% for bilateral enrollment alone to 18.23% with the equity reranker protecting reverse top one, and 9.64% when protecting the reverse top five. The same experiment found a much stronger simple reference: given the enrolled image's identity and its one supplied sentence, direct TF-IDF retrieved a correct alternate sentence for 77.34%. It does not produce ordinary image retrieval or preserve reverse orders. This task therefore demonstrates cross-dataset transfer under a reverse-score constraint, while giving substantial evidence that shared language among a photo's annotations can account for much of the information available to an editor.

## Data and publication

The primary publication is Agrawal et al., “nocaps: novel object captioning at scale,” ICCV 2019. The authors sourced images from Open Images v4 and used crowd workers primed with object-class words to collect multiple captions per image. We use the public validation release for a custom image/text retrieval task after one-caption enrollment. The official benchmark evaluates generated captions through separate submission protocols and metrics. [Paper](https://openaccess.thecvf.com/content_ICCV_2019/html/Agrawal_nocaps_novel_object_captioning_at_scale_ICCV_2019_paper.html) [Official validation download](https://nocaps.org/download)

The download page lists 914 out-domain validation photos, while the current JSON linked from that page records 1,413 out-domain, 2,670 near-domain and 417 in-domain entries (4,500 in total). We used the per-image tags in that exact 6,159,547-byte JSON, independently retrieved through two public URL forms for the same official file; SHA256 2e8071fcd1fa512ce119b56c6fe6af2fc2105f25f0fffafe7032c8c9217c32f6. We make no assumption about the reason for this discrepancy. Annotation ownership was joined using the explicit local integer image ID. The 16-character Open Images IDs identify archived image bytes. The original Flickr photo IDs identify the underlying photographic works across sources.

The source paper identifies the original photograph license as CC BY 2.0. The official Open Images metadata lists individual photographers, landing pages, author profiles, and licenses. We retained only entries with original asset IDs consistent across original URLs and landing pages and with credited CC BY 2.0 metadata. Of the 1,413 out-domain entries, 1,404 satisfied this rule, with no COCO original photo-ID overlap in that group. The predeclared SHA256 ranking selected the first 512 eligible images, then a separate hash ranking chose 128 requests. There were no replacements. All 512 photographic works are distinct by source photo ID, individual JPEG SHA and computed descriptor, and do not overlap the 5,000 original COCO validation photo IDs or available 4,864 archived COCO JPEG fingerprints and descriptors. The noCaps metadata uses local numeric IDs; nine of these happen to equal integer IDs from the *different* COCO namespace. No image was identified by coincidental numeric equality. [Open Images v4](https://storage.googleapis.com/openimages/web/download_v4.html) [CVDF Open Images distribution](https://github.com/cvdfoundation/open-images-dataset)

The original noCaps image proxy returned HTTP 403 on the source check. The official mirrored Open Images validation JPEGs for the registered IDs were available; 159,489,020 bytes were decoded and all original dimensions agreed. The dataset JSON's licenses array is empty. The original photographers retain their rights and the noCaps authors credit crowd workers for caption collection. This release provides public source and photo-attribution metadata, hashes of local processing outputs, code and aggregate statistics, and omits the photographs, captions, token arrays, embeddings, individual rank packets and fitted addresses. No Flickr benchmark split or private Flickr experiment was opened; the underlying Open Images photographs have publicly credited Flickr origins.

## Results

Each enrolled image has nine hidden alternative positives in a gallery of 5,120 captions. The supplied caption is removed for that image. Ties at R@1/5/10 receive exact expected hit probability under uniform ordering of ties. R@5 interval is the paired change against bilateral, in percentage points. We use 10,000 resamples of the 128 image identities with three fixed seeds averaged *within* identity; the 384 seed–image observations are not independent. Intervals are unadjusted for multiple comparisons.

| Method | R@1 % | R@5 % | R@10 % | R@5 paired change, pp [95%] |
|---|---:|---:|---:|---|
| Unedited COCO parent | 0.26 | 2.60 | 3.91 | 0 |
| Bilateral after enrollment | 0.26 | 2.60 | 3.91 | 0 |
| Equity, K=1 | 7.55 | 18.23 | 25.00 | +15.63 [11.20,20.31] |
| Square, K=1 | 6.51 | 18.75 | 25.52 | +16.15 [11.46,21.09] |
| Cubic smoothstep, K=1 | 9.64 | 22.40 | 30.47 | +19.79 [15.10,24.74] |
| Equity, K=5 | 2.86 | 9.64 | 12.24 | +7.03 [3.91,10.68] |
| Square, K=5 | 2.86 | 10.16 | 12.24 | +7.55 [4.43,10.94] |
| Cubic smoothstep, K=5 | 4.17 | 10.16 | 14.32 | +7.55 [4.43,10.94] |
| Direct supplied-caption TF-IDF | 55.08 | 77.34 | 89.06 | R@5 absolute image bootstrap [69.53,84.38] |

All 128 supplied text rays were unique per seed. No visual center conflicted and no text address was disabled. Strict supplied-caption top-one was 0/384 in the parent and 384/384 in the bilateral model and every neural reranker. All 384 observations remain in the alternative-caption denominators. Protecting K=5 retained every incumbent score and boundary tie group for all 5,120 captions × 3 seeds. Protecting K=1 retained top one while 6,467/15,360 equity reverse top-five score/tie groups changed. Compared with the original unedited parent, the bilateral enrollment already changed the first choice in 1/1,152 unrequested image–seed queries and 5/11,520 unrequested caption–seed queries. The following semantic patch added zero changes to those top-one choices. The 128 reference images must still be included in the gallery for the stated cap proof.

With separately pre-calibrated family parameters, cubic improved over equity at K=1 by 4.17 points [1.56,7.03]. With the same *equity* text evidence, threshold and full amplitude, cubic and equity reached 17.97% and 18.23%, respectively; the paired cubic–equity interval is [−2.34,+1.82]. With half amplitude at K=1 cubic reached 17.45% and equity 15.36%, [0.52,3.91] points apart. Complete 18 variants appear in results.json. These controls provide no broad advantage for a finance-specific shape.

The TF-IDF comparison uses the stored enrolled identity to recover its supplied caption, then retrieves the candidate captions by frozen COCO TF-IDF cosine. It has a different serving contract: it does not resolve a new visual query or preserve caption-to-image rankings. Its 77.34% measures readily available lexical identity information. Its success is consistent with the authors' shared keyword priming, which we did not causally test.

## Unknown words and annotation budget

The frozen 2,048-word vocabulary mapped 6,826/55,131 nonpadding tokens (12.38%) to UNK. Of 5,120 captions, 3,913 (76.43%) contained an unknown word, none consisted entirely of unknowns, and 16 were clipped by the 24-token cap. All 128 supplied sentences were distinct, 97 contained unknown words, and no candidate's full token sequence equaled one of the 10,248 original training caption sequences. None of the 4,992 unsupplied candidates exactly matched a supplied sequence. In a post hoc stratification, equity K=1 reached 29.03% among the 31 requests with no unknown word, and 14.78% among the 97 remaining requests (TF-IDF 83.87% and 75.26%). Difficulty and subject matter also differ by stratum; these are descriptive associations.

A secondary four-reference check was fixed after observing the lexical baseline but before reading neural outcomes. It retained all 5,120 candidates and credited only the first four official alternatives by annotation ID, matching the usual positive count of our COCO tests. Bilateral 1.04%, equity K=1 7.03%, equity K=5 3.91%, cubic 7.81%/4.69% and supplied-caption TF-IDF 56.25%. The other five references continued to compete. The original nine-positive and the four-positive task have different ceilings.

## Replay

The existing compact/semantic repository subdirectory contains the original COCO towers, curve and training-only policy/state. The prior independent COCO package supplies the protected training descriptors and historical fingerprints. To rebuild raw inputs, use the sealed official noCaps validation file and the CVDF Open Images validation object archive. A network connection is necessary for a cold start. Keep the private cache outside repository tracking:

```sh
PYTHON=/path/to/python-with-torch bash replay.sh \
  /private/work /path/to/compact /path/to/compact/semantic/fresh
```

An optional fourth argument naming the original COCO captions_val2017.json regenerates the authorship joins and selection receipts. The same root is unnecessary for ordinary replay. The packed COCO transform was rebuilt using only the original COCO 2,048 train images and caption vocabulary, confirming identical 2,304 original training/development text tensors and 2,048 train image tensors. Source files, sample roster and protocols contain the exact hashes. The private input scorer never receives candidate ownership, writes a hash-bound rank packet and only then allows a separate evaluation to score truth. This study computes CPU inference with frozen weights, with approximately ten seconds per seed for all arms after acquiring images. It does not measure end-to-end training costs, prove the visual model learned new object names, or establish a new noCaps captioning leaderboard result.
