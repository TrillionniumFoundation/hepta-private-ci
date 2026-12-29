"""Immutable failed first run; no alternate dataset, source or successful fiction."""
COMMIT = "3391ae7a6b68a5fb95dc193a25498b4149265d59"
SCIENCE = "c6e6e1b91379bf9f6921a5fa72f174bfe275810243911415d358613973a3cedb"
EXECUTOR = "888b43a047fcb9c45f8cf23141d603f48d3b3d779c595629792087f2fe94d213"
ARCHIVE = {"bytes": 5186264, "sha256": "44b59690996c1c63005b026c9598d6103d87d6661c7cf9ea2c057fdc6c2fa8c8"}
OUTER_MANIFEST = "92e4f34b3f22647e43b99c722b978f09a5e7d597eb29d84c0d93774afe82b101"
SCIENCE_MANIFEST = "dd6e6407e902c113979d3c77cd5823c9bd74be318ea87f8b1eed8b4137e1e28f"
QUALIFICATION_MANIFEST = "901fa66e667f543b96663d971b912611cd91d6b5615432f1d52b423d7a80b10e"
JOURNAL = {"bytes": 640760, "sha256": "ed167197fcff2136233398fa747f09814d56b32f4930b152934fa416be07474e"}
ANCHOR = {"bytes": 12522, "sha256": "8169961ce711d28faf0ea9f4d6ae992e095d4257b7836f7eed4a74e1e565f7fc"}
ANCHOR_SEAL = "d5ee04680d7f6e3d6d2791a3bfc9217b6669268de8e37b2b166d4d078ca5ef3d"
HARD_REFERENCE = 0.5069809708285984
PROFILE = "hepta.full400.head-only.query37.static19.v1"
MODEL_SHAPES = {"body": (76,), "adapter": (8,6), "encoder_w": (64,5), "encoder_b": (5,),
 "driver_raw": (5,), "belief_driver": (3,5), "head_w": (8,42), "head_b": (42,)}
EXPECTED = {"encoder":2,"prior_law":2,"initial_state":2,"qvi_step":64,"fixed_controller":1,
 "channel_law":1,"head":148,"terminal":148,"implicit":98,"terminal_reverse":48,"head_reverse":32}
SCOPES = ("static_preparation","query_preparation","query_training","static_training")
MENU = ("derived_bare19","query_initial37","query_trained37","static_initial19","static_trained19")
ETA, PRICE, TOLERANCE = 4.0, .0005, 3e-14
