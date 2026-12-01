"""Read five completed endpoint records and one authenticated public test batch.
No quantizer, edit, dequantization, training input or model call is present.
"""
import base64
import hashlib
import json
import math
from pathlib import Path
from support import pin, read_regular, array_pin

ARMS = ("FP32", "RTN", "P2_STORED", "DET_CONV", "DET_CONV_FC")
LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")
SHAPES = {"conv1": (8,3,3,3), "conv2": (16,8,3,3),
          "conv3": (32,16,3,3), "conv4": (48,32,3,3), "fc": (10,48)}
MANIFEST_PIN = {"bytes":8535,"sha256":"a5112d08a06260c0eaeb25b4091397e8635e3e3a26752b4cdb9c62670609a08c"}
RECORDS = {
    "FP32": (15,"ARRAY_DECODE_RETURNED_float32_folded.npz",110822,"262c2ec88e0e19bfd3e78ce8db1f27e3a4b30aa332b48860d29eda7ee0c3658c"),
    "RTN": (41,"NATIVE_DEQUANTIZED_RTN",110804,"d9950d4c8f0dbca60091e7fb85b801569518f9ca9aa557e295568a350752ec7d"),
    "P2_STORED": (44,"NATIVE_DEQUANTIZED_P2_STORED",110810,"f10fef30ba33d857647ecc88f34edb99d201a1ab352c62bee1d926790287a6e9"),
    "DET_CONV": (47,"NATIVE_DEQUANTIZED_DET_CONV",110809,"bbdeb0581fd8db59f15dde2a24c4c79d1eda8bb76004c915c016b5f879ae50ba"),
    "DET_CONV_FC": (50,"NATIVE_DEQUANTIZED_DET_CONV_FC",110812,"b5e5b0c3d482bd9ec8590d67b875c74d64f46e652d3c7ba98378106a5fb9edd3"),
}
TEST_MD5 = "40351d587109b95175f43aff81a1287e"

def authenticate(endpoint_root, data_root, budget, save, progress):
    endpoint_root, data_root = Path(endpoint_root), Path(data_root)
    raw = {"ENDPOINTS.json": read_regular(endpoint_root/"ENDPOINTS.json", MANIFEST_PIN)}
    for arm in ARMS:
        budget()
        _, _, size, digest = RECORDS[arm]
        name = arm + ".record.jsonl"
        raw[name] = read_regular(endpoint_root/name, {"bytes":size,"sha256":digest})
    # The manifest and all five complete original record identities precede JSON
    # interpretation, ndarray decode, pickle loading and any model arithmetic.
    save("SAVED_ENDPOINT_FILES_ORIGINAL_BYTES", raw)
    progress["endpoint_files_authenticated"] = 6
    manifest = json.loads(raw["ENDPOINTS.json"])
    if manifest["schema"] != "hepta.cifar-five-arm.saved-endpoints.v1" or manifest["status"] != "COMPLETED_ENDPOINT_BYTES_ONLY":
        raise ValueError("completed endpoint manifest")
    if tuple(x["arm"] for x in manifest["arms"]) != ARMS:
        raise ValueError("fixed arm order")
    parsed = {}
    for arm, item in zip(ARMS, manifest["arms"]):
        sequence, name, size, digest = RECORDS[arm]
        if (item["file"] != arm+".record.jsonl" or item["sequence"] != sequence
                or item["name"] != name or item["record"] != {"bytes":size,"sha256":digest}):
            raise ValueError("manifest/record linkage")
        obj = json.loads(raw[item["file"]])
        if obj["sequence"] != sequence or obj["name"] != name or set(obj["returned"]) != set(LAYERS):
            raise ValueError("completed original record schema")
        decoded_words = {}
        for layer in LAYERS:
            if set(obj["returned"][layer]) != {"weight","bias"}:
                raise ValueError("fixed layer fields")
            decoded_words[layer] = {}
            for field, shape in (("weight",SHAPES[layer]),("bias",(SHAPES[layer][0],))):
                a = obj["returned"][layer][field]
                if (a["type"] != "ndarray_original_words" or a["serialization"] != "C"
                        or a["dtype"] != "<f4" or a["shape"] != list(shape)):
                    raise ValueError("fixed original F32 array")
                value = base64.b64decode(a["base64"], validate=True)
                expect = {"bytes":a["bytes"],"sha256":a["sha256"]}
                if pin(value) != expect or len(value) != 4*math.prod(shape):
                    raise ValueError("F32 payload identity")
                if item["arrays"][layer+"."+field] != {"shape":list(shape),"dtype":"<f4",**expect}:
                    raise ValueError("array/manifest linkage")
                decoded_words[layer][field] = value
        parsed[arm] = decoded_words
    test = read_regular(data_root/"test_batch", cap=64*1024*1024)
    if hashlib.md5(test, usedforsecurity=False).hexdigest() != TEST_MD5:
        raise ValueError("published original CIFAR test_batch MD5")
    transfer_raw = read_regular(data_root/"DATA_RECEIPT.json", cap=262144)
    save("DATA_RECEIPT_ORIGINAL_BYTES", transfer_raw)
    transfer = json.loads(transfer_raw)
    if (transfer["schema"] != "hepta.cifar10.public-test-transfer.v1" or transfer["status"] != "COMPLETE"
            or transfer["url"] != "https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz"
            or transfer["archive_md5"] != "c58f30108f718f92721af3b95e74349a"
            or transfer["test_batch"] != {**pin(test),"md5":TEST_MD5}
            or transfer["training_batch_decodes"] != 0):
        raise ValueError("completed predeclared data delivery")
    save("AUTHENTICATED_TEST_BATCH", {**pin(test),"md5":TEST_MD5,
         "original_file_retained_outside_result":True,"whole_bytes_exported_in_result":False,
         "trust_basis":"predeclared official HTTPS URL and published archive/member MD5; observed SHA256 recorded"})
    progress["test_batch_authenticated"] = True
    budget()
    return parsed, test, manifest, raw, transfer_raw

def decode(np, parsed, budget, save, progress):
    result = {}
    progress["endpoint_arrays_decoded"] = 0
    for arm in ARMS:
        result[arm] = {}
        for layer in LAYERS:
            result[arm][layer] = {}
            for field, shape in (("weight",SHAPES[layer]),("bias",(SHAPES[layer][0],))):
                budget()
                a = np.frombuffer(parsed[arm][layer][field], dtype="<f4").reshape(shape)
                result[arm][layer][field] = a
                progress["endpoint_arrays_decoded"] += 1
                save("ENDPOINT_VIEW_RETURNED", {"arm":arm,"layer":layer,"field":field,
                     "array":array_pin(a),"readonly":not a.flags.writeable})
                if a.dtype.str != "<f4" or a.flags.writeable or not np.isfinite(a).all():
                    raise ValueError("finite immutable native F32 endpoint")
    # Shared biases and the protected FC of P2/conv-only are original byte facts.
    for arm in ARMS:
        for layer in LAYERS:
            if parsed[arm][layer]["bias"] != parsed["FP32"][layer]["bias"]:
                raise ValueError("protected original bias words")
    for arm in ("P2_STORED","DET_CONV"):
        if parsed[arm]["fc"]["weight"] != parsed["RTN"]["fc"]["weight"]:
            raise ValueError("protected conv-only FC words")
    return result
