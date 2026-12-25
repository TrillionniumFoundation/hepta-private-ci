# Licensing and external resources

The repository contains project-authored experimental code, prompts, quantitative results, diagnosis evidence, and small target classifiers trained by the study team. The GitHub repository includes the [Apache License 2.0](../LICENSE).

Third-party libraries are installed separately. Dataset preparation retrieves MNIST and Fashion-MNIST from their distributors. The release includes split indices, hashes, class labels for paired statistics and derived predictions. It does not redistribute the underlying images. [torchvision MNIST](https://docs.pytorch.org/vision/stable/generated/torchvision.datasets.MNIST.html) · [Fashion-MNIST project license](https://github.com/zalandoresearch/fashion-mnist/blob/master/LICENSE)

Local editors require separately obtained model weights and inference software. Their licenses apply independently of any future project license. Astra access is governed by the provider and account. [Gemma 31B model card](https://huggingface.co/google/gemma-4-31B-it) · [Gemma 12B model card](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf) · [Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct) · [llama.cpp](https://github.com/ggml-org/llama.cpp)
