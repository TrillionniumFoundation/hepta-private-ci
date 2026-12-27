from torch import nn

def apply_patch(model, calib_data):
    model.activation = nn.Identity()
    return model
