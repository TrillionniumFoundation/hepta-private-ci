"""Frozen PFT-13 natural text profile; no runtime configuration search."""
PROFILE = "pft.pythia14m.natural-readout.v1"
PROTOCOL_GIT_BLOB = "83c79896d3411dfa47125d8ae3e2651ee86d9c48"
MODEL_REVISION = "cf967c0a9a04383db6f7b1108d86b2962634b4ac"
PINS = {
 "model.safetensors": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1",
 "config.json": "f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17",
 "tokenizer.json": "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2",
 "frankenstein.txt": "2b97b7f8aad508649481d8dd4f6b54f9b965ddb3ba634e9151c815f537b49e42",
 "time_machine.txt": "2892e919000e17c83e1dac51b30f4675db50536b644d7579fe8a89bb399a9bdc",
}
CONTEXT = 128
BATCH = 16
THREADS = 4
COUNTS = {"adaptation": (2048, 512, 512), "protection": (256, 128, 128)}
PARTITIONS = ("train", "calibration", "test")
RHOS = (1e-6, 1e-3, 1e-1)
BETAS = (1, 16, 256)
SEED = 20261217
RIDGE_TOLERANCE = 1e-8
CE_TOLERANCE = 1e-7
CG_MAXIMUM = 4096
CE_MAX_ITERATIONS = 2000
CE_MAX_EVALUATIONS = 10000
SCIENTIFIC_TOKEN_UPPER_BOUND = 925952
SOURCE_FILES = (
 "natural_protocol.py", "prepare_natural_inputs.py", "natural_objectives.py",
 "natural_runtime.py", "natural_fit.py", "natural_evaluate.py",
 "test_natural_worker.py",
)
