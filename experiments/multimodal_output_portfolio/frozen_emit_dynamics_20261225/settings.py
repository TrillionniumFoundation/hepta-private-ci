"""Predeclared restricted-dynamics study; no arrays or contexts at import."""
PROFILE = "hepta.qvi.frozen-emit-dynamics.v1.cap40"
REFERENCE_COMMIT = "c857bd006a0382c6ea1e16f495ad7d8a2733c91a"
REFERENCE_MANIFEST = "94708180c32015a1358dcf739fcb205d631cb43662d8f0608813dc1eb97ae0a8"
ANCHOR_NPZ_SHA256 = "f895b11e9c9915d82e3bc5ea9a835fa9a971152d61e1b19bc0058130975f4d0f"
SIGNAL_ID = "1652d53e1be9d4d50ac90415b1c32587844aeae1df1fc84da067285759a9bb81"
TARGET_ID = "f7955eb7435beac38fc022e92db25b0f5497f67983c5c09a67caf208dad12923"
SHAPES = {"encoder_w":(64,5),"encoder_b":(5,),"body":(76,),"adapter":(8,6),
          "driver_raw":(2,5),"actor_w":(15,3),"actor_b":(3,),
          "head_w":(8,42),"head_b":(42,)}
SPLITS = {"qualification":(20261225030,2),"fit":(20261225031,16),
          "selection":(20261225032,32),"evaluation":(20261225033,64)}
ETA, PRICE, CAP, FREE_SIZE = 4., .0005, 40, 78
BOX, MAX_UPDATES, ARMIJO = 16., 32, 1e-4
TRIAL_STEPS = tuple(100.*2.**(-k) for k in range(12))
CHECKPOINT_UPDATES = (8,16,24,32)
SELECTION_MARGIN = 1e-10
