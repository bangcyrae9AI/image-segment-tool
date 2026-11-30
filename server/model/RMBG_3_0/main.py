"""RMBG 3.0 adapter preserving the existing server's inference contract.

Reference: https://huggingface.co/briaai/RMBG-3.0#quick-start
"""

import json
import logging
import os

import numpy as np
import torch
from PIL import Image, ImageFilter, ImageOps

LOGGER = logging.getLogger(__name__)
MODEL_ID = "briaai/RMBG-3.0"
BASE_ID = "briaai/Fibo-2.0-edit-turbo"
INSTRUCTION = (
    "Generate a detailed grayscale alpha matte. Map the opaque foreground to white and the "
    "background to black. Produce soft, anti-aliased grayscale gradients at the edges of the "
    "subject to represent fine details and transparency."
)
PROMPT = json.dumps({"edit_instruction": INSTRUCTION})
FONT_NAMES = ("Aileron-Regular.otf", "DejaVuSans.ttf")


class RMBG3:
    def __init__(self, device="cuda:0", placement="balanced", max_memory_gib=21, seed=0):
        self.device = torch.device(device)
        self.seed = int(seed)
        if placement not in {"balanced", "none", "model", "sequential"}:
            raise ValueError("RMBG_PLACEMENT must be balanced, none, model or sequential.")
        if max_memory_gib <= 0:
            raise ValueError("RMBG_MAX_MEMORY_GIB must be positive.")
        if self.device.type != "cuda" or not torch.cuda.is_available():
            raise RuntimeError("RMBG 3.0 requires a CUDA-enabled PyTorch installation and NVIDIA GPU.")
        gpu_index = self.device.index if self.device.index is not None else 0
        if gpu_index >= torch.cuda.device_count():
            raise ValueError("RMBG_DEVICE refers to a GPU that is not visible to this process.")
        if placement == "balanced" and torch.cuda.device_count() < 2:
            raise RuntimeError(
                "Balanced placement requires two visible GPUs. Expose both GPUs or use "
                "RMBG_PLACEMENT=model for CPU offload on a single 24 GB GPU."
            )

        # Import only when a worker actually needs the model, never in Django startup.
        from accelerate import dispatch_model
        from diffusers import AutoModel, BriaFibo2Pipeline
        from huggingface_hub import hf_hub_download
        from huggingface_hub.errors import GatedRepoError

        try:
            # These two gated repositories both require access. Resolve the fonts first
            # so missing base-model access fails before downloading the transformer.
            self.fonts = [hf_hub_download(BASE_ID, n, subfolder="fonts") for n in FONT_NAMES]
            transformer = AutoModel.from_pretrained(
                MODEL_ID, subfolder="transformer", dtype=torch.bfloat16
            )
            load_options = {"transformer": transformer, "dtype": torch.bfloat16}
            if placement == "balanced":
                load_options.update(
                    device_map="balanced",
                    max_memory={
                        index: f"{max_memory_gib}GiB" for index in range(torch.cuda.device_count())
                    },
                )
            self.pipe = BriaFibo2Pipeline.from_pretrained(BASE_ID, **load_options)
            if placement == "balanced":
                # Diffusers dispatches components loaded internally, but not the
                # already-instantiated RMBG transformer passed above. Dispatch it
                # explicitly to its planned GPU, with hooks for cross-GPU inputs.
                device_map = self.pipe.hf_device_map
                if "transformer" not in device_map or any(
                    target in {"cpu", "disk"} for target in device_map.values()
                ):
                    raise RuntimeError(
                        "The pipeline does not fit in the configured GPU memory budget. "
                        "Use RMBG_PLACEMENT=model or increase RMBG_MAX_MEMORY_GIB."
                    )
                self.pipe.transformer = dispatch_model(
                    transformer, device_map={"": device_map["transformer"]}, force_hooks=True
                )
                LOGGER.info("RMBG 3.0 GPU placement: %s", device_map)
            elif placement == "model":
                self.pipe.enable_model_cpu_offload(gpu_id=gpu_index)
            elif placement == "sequential":
                self.pipe.enable_sequential_cpu_offload(gpu_id=gpu_index)
            else:
                self.pipe.to(self.device)
            self.pipe.vae.enable_tiling()
        except GatedRepoError as exc:
            raise RuntimeError(
                "Accept access terms for briaai/RMBG-3.0 AND briaai/Fibo-2.0-edit-turbo "
                "on Hugging Face, then provide an HF_TOKEN with read access."
            ) from exc

    @classmethod
    def from_environment(cls):
        return cls(
            device=os.getenv("RMBG_DEVICE", "cuda:0"),
            placement=os.getenv("RMBG_PLACEMENT", "balanced"),
            max_memory_gib=int(os.getenv("RMBG_MAX_MEMORY_GIB", "21")),
            seed=int(os.getenv("RMBG_SEED", "0")),
        )

    def inference(self, image, parameters=None):
        parameters = parameters or {}
        if isinstance(image, np.ndarray):
            if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] not in (3, 4):
                raise ValueError("Expected an 8-bit BGR or BGRA image.")
            # Preserve the former OpenCV/BGR input contract.
            image = Image.fromarray(image[:, :, :3][:, :, ::-1])
        if not isinstance(image, Image.Image):
            raise ValueError("Input image could not be read.")
        source = ImageOps.exif_transpose(image).convert("RGB")
        try:
            with torch.inference_mode():
                result = self.pipe(
                    prompt=PROMPT,
                    image=source,
                    num_inference_steps=4,
                    guidance_scale=1.0,
                    # A CPU generator works across device maps and CPU-offload modes.
                    generator=torch.Generator("cpu").manual_seed(self.seed),
                    fonts=self.fonts,
                ).images[0]
        except torch.cuda.OutOfMemoryError as exc:
            raise RuntimeError(
                "RMBG 3.0 ran out of GPU memory. Stop other GPU workloads or set "
                "RMBG_PLACEMENT=model (slower, uses system RAM)."
            ) from exc
        mask = result.convert("L").resize(source.size, Image.Resampling.LANCZOS)
        blur = parameters.get("mask_blur", 0)
        offset = int(parameters.get("mask_offset", 0))
        if blur > 0:
            mask = mask.filter(ImageFilter.GaussianBlur(radius=blur))
        if offset:
            operation = ImageFilter.MaxFilter(3) if offset > 0 else ImageFilter.MinFilter(3)
            for _ in range(abs(offset)):
                mask = mask.filter(operation)
        if parameters.get("invert_output", False):
            mask = ImageOps.invert(mask)
        source.putalpha(mask)
        return [source]
