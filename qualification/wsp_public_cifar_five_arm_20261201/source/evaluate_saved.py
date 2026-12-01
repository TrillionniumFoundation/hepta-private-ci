"""Fixed five-arm source-native NumPy replay; no calibration or endpoint edits."""
import time
from saved_inputs import ARMS, LAYERS
from support import array_pin, pin

def endpoint_unchanged(np, endpoints, original_words):
    for arm in ARMS:
        for layer in LAYERS:
            for field in ("weight","bias"):
                a = endpoints[arm][layer][field]
                if (a.dtype.str!="<f4" or not a.flags.c_contiguous or a.flags.writeable
                        or a.tobytes(order="C")!=original_words[arm][layer][field]):
                    raise ValueError("saved endpoint words changed")
    return True

def classification(np, predicted, labels, classes):
    hits = predicted == labels
    n = int(labels.size)
    correct = int(np.count_nonzero(hits))
    per_class = {}
    for i,name in enumerate(classes):
        selected = labels == i
        total = int(np.count_nonzero(selected))
        got = int(np.count_nonzero(hits & selected))
        if total != 1000: raise ValueError("original balanced CIFAR test labels")
        per_class[name]={"correct":got,"total":total,
                         "author_display_percent":round(100*float(hits[selected].mean()),1)}
    return {"correct":correct,"total":n,
            "author_display_percent":round(100*float(hits.mean()),2),
            "exact_accuracy":{"numerator":correct,"denominator":n},
            "per_class":per_class}

def paired(np, candidate, reference, labels):
    new,old = candidate == labels, reference == labels
    return {"total":int(labels.size),
            "same_predicted_label":int(np.count_nonzero(candidate == reference)),
            "different_predicted_label":int(np.count_nonzero(candidate != reference)),
            "both_correct":int(np.count_nonzero(new & old)),
            "candidate_correct_reference_wrong":int(np.count_nonzero(new & ~old)),
            "candidate_wrong_reference_correct":int(np.count_nonzero(~new & old)),
            "both_wrong":int(np.count_nonzero(~new & ~old))}

def run(np, author, endpoints, original_words, x, y, budget, save, progress):
    if (x.shape!=(10000,3,32,32) or x.dtype.str!="<f4" or not x.flags.c_contiguous
            or x.flags.writeable or y.shape!=(10000,) or y.dtype.str!="<i8"
            or y.flags.writeable):
        raise ValueError("fixed normalized test layout")
    initial_data={"normalized_test":array_pin(x),"labels":array_pin(y)}
    save("FIXED_TEST_INPUT_IDENTITY",initial_data)
    original_forward=author["forward_folded"]
    original_conv=author["conv3x3"]
    original_predict=author["predict"]
    c={"full_forward_attempts":0,"full_forward_returns":0,"full_forward_frames_fsynced":0,
       "conv3x3_attempts":0,"conv3x3_returns":0,"predict_attempts":0,"predict_returns":0,
       "predicted_labels_returned":0,"arms_completed":0}
    progress["work"] = c
    current={"arm":None,"batch":0}
    predictions, summaries = {}, {}
    def counted_conv(a,w,b):
        c["conv3x3_attempts"] += 1
        result=original_conv(a,w,b)
        c["conv3x3_returns"] += 1
        return result
    def retained_forward(layers,batch):
        budget()
        arm = current["arm"]
        ordinal = current["batch"]
        if arm not in ARMS or not 0<=ordinal<20 or batch.shape!=(500,3,32,32):
            raise ValueError("exact arm/batch census")
        if layers is not endpoints[arm]:
            raise ValueError("unchanged fixed endpoint reference")
        start_cpu,start_wall=time.process_time(),time.monotonic()
        conv_before=c["conv3x3_attempts"]
        c["full_forward_attempts"] += 1
        logits=original_forward(layers,batch)
        c["full_forward_returns"] += 1
        # Preserve the complete returned frame before validation or a later budget
        # rejection. Only fsynced frames are counted as durable.
        save("FORWARD_RETURNED",{"arm":arm,"batch":ordinal,"test_offset":ordinal*500,
             "logits":logits,"cpu_before_frame_write":time.process_time()-start_cpu,
             "wall_before_frame_write":time.monotonic()-start_wall,
             "conv_attempts_in_returned_call":c["conv3x3_attempts"]-conv_before})
        c["full_forward_frames_fsynced"] += 1
        current["batch"] += 1
        if (type(logits) is not np.ndarray or logits.shape!=(500,10) or logits.dtype.str!="<f4"
                or not np.isfinite(logits).all() or c["conv3x3_attempts"]-conv_before!=4
                or c["conv3x3_attempts"]!=c["conv3x3_returns"]):
            raise ValueError("finite F32 500x10 source-native returned logits")
        budget()
        return logits
    author["conv3x3"]=counted_conv
    author["forward_folded"]=retained_forward
    try:
        for arm in ARMS:
            budget()
            endpoint_unchanged(np,endpoints,original_words)
            current.update(arm=arm,batch=0)
            arm_cpu,arm_wall=time.process_time(),time.monotonic()
            c["predict_attempts"] += 1
            predicted=original_predict(endpoints[arm],x,500)
            c["predict_returns"] += 1
            c["predicted_labels_returned"] += int(predicted.size)
            save("PREDICT_RETURNED",{"arm":arm,"predictions":predicted,
                 "source_predict_batches":current["batch"]})
            if (type(predicted) is not np.ndarray or predicted.shape!=(10000,)
                    or predicted.dtype.str!="<i8" or current["batch"]!=20
                    or not ((predicted>=0)&(predicted<10)).all()):
                raise ValueError("original argmax prediction shape/range")
            predicted.flags.writeable=False
            predictions[arm]=predicted
            unchanged=endpoint_unchanged(np,endpoints,original_words)
            data_now={"normalized_test":array_pin(x),"labels":array_pin(y)}
            if data_now!=initial_data:
                raise ValueError("normalized input or label words changed")
            summary=classification(np,predicted,y,author["CLASSES"])
            summary.update(endpoint_words_unchanged=unchanged,normalized_inputs_unchanged=True,
                full_forward_calls=20,returned_predictions=10000,
                self_cpu_before_summary_write=time.process_time()-arm_cpu,
                self_wall_before_summary_write=time.monotonic()-arm_wall)
            save("ARM_SUMMARY_RETURNED",{"arm":arm,"summary":summary})
            summaries[arm]=summary
            c["arms_completed"] += 1
            budget()
        paired_results={}
        for reference in ("FP32","RTN"):
            paired_results[reference]={}
            for arm in ARMS:
                budget()
                value=paired(np,predictions[arm],predictions[reference],y)
                save("PAIRED_DESCRIPTION_RETURNED",{"arm":arm,"reference":reference,"counts":value})
                paired_results[reference][arm]=value
        if c!={"full_forward_attempts":100,"full_forward_returns":100,"full_forward_frames_fsynced":100,
               "conv3x3_attempts":400,"conv3x3_returns":400,"predict_attempts":5,"predict_returns":5,
               "predicted_labels_returned":50000,"arms_completed":5}:
            raise ValueError("fixed complete scientific census")
        budget()
        return {"arms":summaries,"paired_descriptions":paired_results,"work":dict(c),
                "source_implied_FC_evaluations_in_completed_forwards":100,
                "distinct_original_test_examples":10000,"repeat_evaluations_of_same_test_set":5,
                "new_quantization_calls":0,"new_edit_calls":0,"new_dequantizations":0,
                "new_training_steps":0,"new_writer_calls":0,
                "author_hardware_word_parity_established":False,
                "blind_validation":False,"Hepta_quality_or_adoption_authority":False}
    finally:
        author["forward_folded"]=original_forward
        author["conv3x3"]=original_conv
