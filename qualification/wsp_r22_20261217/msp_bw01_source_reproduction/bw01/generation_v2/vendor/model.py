import torch
from torch import nn


class DecoderModel(nn.Module):
    def __init__(self, encoder, decoder):
        super().__init__()
        self.encoder = nn.Linear(encoder.shape[1], encoder.shape[0], bias=False, dtype=encoder.dtype)
        self.decoder = nn.Linear(decoder.shape[1], decoder.shape[0], bias=False, dtype=decoder.dtype)
        self.activation = nn.ReLU()
        with torch.no_grad():
            self.encoder.weight.copy_(encoder)
            self.decoder.weight.copy_(decoder)
        self.requires_grad_(False)
        self.eval()

    def encode(self, inputs):
        return self.activation(self.encoder(inputs))

    def forward(self, inputs):
        return self.decoder(self.encode(inputs))
