"""Immutable historical bytes; current absolute locations are supplied separately."""
SOURCES = {
    "digits_train": {"bytes":211074,"sha256":"912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5","layouts":{"x.npy":["<f4",[1078,128]],"target.npy":["<f4",[1078,64]],"label.npy":["<i8",[1078]],"id.npy":["<i8",[1078]]}},
    "digits_val_x": {"bytes":56461,"sha256":"700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0","layouts":{"x.npy":["<f4",[359,128]],"id.npy":["<i8",[359]]}},
    "digits_val_y": {"bytes":15613,"sha256":"dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942","layouts":{"target.npy":["<f4",[359,64]],"label.npy":["<i8",[359]],"id.npy":["<i8",[359]]}},
    "digits_test_x": {"bytes":57173,"sha256":"ac532a4762e0f831b630e8d38462f7aacdbeed14f907d3724cea6624fbbac3bf","layouts":{"x.npy":["<f4",[360,128]],"id.npy":["<i8",[360]]}},
    "digits_test_y": {"bytes":15535,"sha256":"db01b75891df567b4b074e06beff3ca26fae4ac356a47614c26c33d1f66dbf73","layouts":{"target.npy":["<f4",[360,64]],"label.npy":["<i8",[360]],"id.npy":["<i8",[360]]}},
    "external_x": {"bytes":594427,"sha256":"5815b8e163dfa3f27d6bce56391cd3c5b0f19a7197798da96226bf0ec0cc193d","layouts":{"x.npy":["<f4",[3823,128]],"id.npy":["<i8",[3823]]}},
    "external_y": {"bytes":153209,"sha256":"430adc4f9c81cd9db77093dd30ff61d6b4ab34c716fd55a4741be654f3f1dbbf","layouts":{"target.npy":["<f4",[3823,64]],"label.npy":["<i8",[3823]],"id.npy":["<i8",[3823]]}},
    "current_training": {"bytes":101091,"sha256":"1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47","layouts":{"x.npy":["<f4",[512,128]],"target.npy":["<f4",[512,64]],"label.npy":["<i8",[512]],"id.npy":["<i8",[512]]}},
    "usps_test_raw": {"bytes":1831726,"sha256":"a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e","layouts":None},
}
DOMAINS = ("digits_all_1797", "external_optdigits_3823", "usps_test_2007", "current_training_512")
ROWS = (1797, 3823, 2007, 512)
DIGEST_FIELDS = ("raw_usps16_rational_sha256", "target_f64le_sha256", "public_f64le_sha256")
IO_CAPS = {"input_file_read_attempts":18,"input_file_read_returned":18,"input_bytes_read":6072636,"NPZ_open_attempts":8,"NPZ_open_returned":8,"NPY_member_read_attempts":23,"NPY_member_read_returned":23,"NPY_uncompressed_bytes_read":4891227}
