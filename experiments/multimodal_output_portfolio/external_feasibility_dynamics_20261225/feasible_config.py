"""Immutable new method settings; original physics and first study unchanged."""
PROFILE = "hepta.qvi.external-feasibility-first.v1.cap40"
MARGIN = 1e-10
RESTORATION_ITERATIONS = 32
NDU_ITERATIONS = 32
ITERATIONS_PER_SEGMENT = 4
MAX_SEGMENTS = 16
CHECKPOINTS = (8,16,24,32)
FIT_FILE_SHA256 = "8b61f7f6f138f94208bd46a078650a84b66376c40ae14be2fba5ddd22d3ffc5a"
FIT_WORDS_SHA256 = "2e8e57811ebe5fe05c77fdb6be4f9eab62426bd63d1720697d3c134e19fd72f3"
QUALIFICATION_INPUT_SHA256 = "75e59f9c0c4442db99f3706aa9eb02a2727d83efdf838aeef9a83d25e351b7b5"
PARENT_MANIFEST = "e2d5475c24fe6f99f9b4ebb7374c0fd5d94ca06c5b83c88477c682d47476ca0e"
CONTINUATION_MANIFEST = "b982415d462f5658166626e761977789d53ba45504086c93a4b6cd8fc56ac402"
NEW_SPLITS = {"selection":(20261225042,32),"evaluation":(20261225043,64)}
CANDIDATES = (("anchor",1),("restoration8",2),("restoration16",3),
              ("restoration24",4),("restoration32",5),("feasible_entry",6),
              ("ndu8",7),("ndu16",8),("ndu24",9),("ndu32",10),("early_final",11))
