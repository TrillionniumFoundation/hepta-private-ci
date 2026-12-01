"""DRAFT single final AdaRound endpoint, exact author test ordering/forward.
No validation scoring, best-iterate choice, FP32 baseline replay or new quantizer.
"""
from restricted_loop import words, field_pins


def evaluate_once(np, namespace, endpoint, test_images, labels, budget, sink):
    if namespace.get("_restricted_ada_test_started"):
        raise ValueError("one final test only")
    namespace["_restricted_ada_test_started"] = True
    if (test_images.shape != (10000,3,32,32) or test_images.dtype != np.dtype("<f4") or
        labels.shape != (10000,) or labels.dtype != np.dtype("<i8") or
        not ((labels >= 0) & (labels < 10)).all()):
        raise ValueError("original normalized test/label shape")
    if any(int((labels == i).sum()) != 1000 for i in range(10)):
        raise ValueError("original balanced test identity guard")
    baseline = {"endpoint": field_pins(np, endpoint), "images": words(np, test_images),
                "labels": words(np, labels)}
    sink("TEST_INPUT_IDENTITIES", baseline)
    sink("TEST_LABELS", labels)
    counts = {"forward_attempted":0, "forward_returned":0,
              "conv_attempted":0, "conv_returned":0}
    original_forward, original_conv = namespace["forward_folded"], namespace["conv3x3"]
    def conv(x, w, b):
        budget(); counts["conv_attempted"] += 1
        out = original_conv(x,w,b)
        counts["conv_returned"] += 1
        return out
    def forward(model, batch):
        budget()
        if model is not endpoint or batch.shape != (500,3,32,32):
            raise ValueError("one fixed endpoint/default 500 batch")
        counts["forward_attempted"] += 1
        out = original_forward(model,batch)
        counts["forward_returned"] += 1
        sink("TEST_LOGITS_RETURNED", {"batch":counts["forward_returned"]-1,"logits":out})
        if out.shape != (500,10) or out.dtype != np.dtype("<f4") or not np.isfinite(out).all():
            raise ValueError("finite original returned F32 logits")
        budget()
        return out
    namespace["conv3x3"], namespace["forward_folded"] = conv, forward
    try:
        prediction = namespace["predict"](endpoint,test_images)
        sink("TEST_PREDICTIONS_RETURNED", prediction)
        sink("TEST_RETURNED_COUNTS", dict(counts))
        if counts != {"forward_attempted":20,"forward_returned":20,"conv_attempted":80,"conv_returned":80}:
            raise ValueError("exact single test census")
        if prediction.shape != (10000,) or not ((prediction >= 0) & (prediction < 10)).all():
            raise ValueError("returned labels")
        current = {"endpoint":field_pins(np,endpoint),"images":words(np,test_images),"labels":words(np,labels)}
        if current != baseline:
            raise ValueError("endpoint/data changed")
        correct = int((prediction == labels).sum())
        by_class = {c:{"correct":int((prediction[labels == i] == i).sum()),"total":1000,
                       "author_percent_display":round(100*float((prediction[labels == i] == i).mean()),1)}
                    for i,c in enumerate(namespace["CLASSES"])}
        result = {"status":"TEST_RETURNED","correct":correct,"total":10000,
                  "author_percent_display":round(100*float((prediction == labels).mean()),2),
                  "per_class":by_class,"counts":dict(counts),"accuracy_acceptance_threshold":None,
                  "validation_predictions":0,"selection_after_test":False}
        sink("TEST_SUMMARY",result);budget()
        return result
    except BaseException as exc:
        sink("TEST_FAILED_PREFIX",{"type":type(exc).__name__,"message":str(exc),"counts":dict(counts)})
        raise
    finally:
        # Restore only our Python observation bindings; no model reloading.
        namespace["conv3x3"],namespace["forward_folded"] = original_conv,original_forward
