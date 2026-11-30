"""Contract tests using real Pillow/NumPy/Torch and a simulated model output.

No weights, network, CUDA, database or broker are required.
"""

import importlib
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import torch
from PIL import Image

from model.RMBG_3_0.main import BASE_ID, MODEL_ID, PROMPT, RMBG3


class InferenceTests(unittest.TestCase):
    def setUp(self):
        self.engine = object.__new__(RMBG3)
        self.engine.seed = 12
        self.engine.fonts = ["regular.otf", "sans.ttf"]
        self.matte = Image.new("L", (5, 5), 0)
        self.matte.putpixel((2, 2), 255)
        self.engine.pipe = Mock(return_value=types.SimpleNamespace(images=[self.matte]))
        self.source = Image.new("RGB", (5, 5), (13, 41, 107))

    def test_preserves_rgb_size_soft_alpha_and_caller_image(self):
        self.engine.pipe.return_value.images = [Image.fromarray(np.array([[0, 128, 255]], dtype=np.uint8))]
        result = self.engine.inference(self.source)[0]
        self.assertEqual((result.mode, result.size), ("RGBA", self.source.size))
        np.testing.assert_array_equal(np.asarray(result)[:, :, :3], np.asarray(self.source))
        self.assertTrue(np.any((np.asarray(result)[:, :, 3] > 0) & (np.asarray(result)[:, :, 3] < 255)))
        self.assertEqual(self.source.mode, "RGB")

    def test_official_prompt_and_four_step_contract(self):
        self.engine.inference(self.source)
        options = self.engine.pipe.call_args.kwargs
        self.assertIn("Generate a detailed grayscale alpha matte.", json.loads(PROMPT)["edit_instruction"])
        self.assertEqual(options["prompt"], PROMPT)
        self.assertEqual(options["num_inference_steps"], 4)
        self.assertEqual(options["guidance_scale"], 1.0)
        self.assertEqual(options["fonts"], self.engine.fonts)
        self.assertEqual(options["generator"].initial_seed(), 12)
        self.assertEqual(options["generator"].device.type, "cpu")

    def test_offset_expands_and_erodes(self):
        expanded = self.engine.inference(self.source, {"mask_offset": 1})[0]
        self.assertEqual(np.count_nonzero(np.asarray(expanded)[:, :, 3]), 9)
        self.engine.pipe.return_value.images = [expanded.getchannel("A")]
        eroded = self.engine.inference(self.source, {"mask_offset": -1})[0]
        self.assertEqual(np.count_nonzero(np.asarray(eroded)[:, :, 3]), 1)

    def test_blur_and_invert(self):
        blurred = self.engine.inference(self.source, {"mask_blur": 1})[0].getchannel("A")
        self.assertGreater(blurred.getpixel((1, 2)), 0)
        self.assertLess(blurred.getpixel((2, 2)), 255)
        inverted = self.engine.inference(self.source, {"invert_output": True})[0].getchannel("A")
        self.assertEqual(inverted.getpixel((2, 2)), 0)
        self.assertEqual(inverted.getpixel((0, 0)), 255)

    def test_bgr_input_and_invalid_input(self):
        image = np.zeros((2, 3, 3), dtype=np.uint8)
        image[:] = [10, 20, 30]
        self.assertEqual(self.engine.inference(image)[0].getpixel((0, 0))[:3], (30, 20, 10))
        for invalid in (None, np.zeros((2, 3)), np.zeros((2, 3, 3), dtype=np.float32)):
            with self.subTest(invalid=type(invalid)), self.assertRaises(ValueError):
                self.engine.inference(invalid)

    def test_exif_orientation(self):
        image = Image.new("RGB", (3, 7))
        image.getexif()[274] = 6
        self.assertEqual(self.engine.inference(image)[0].size, (7, 3))

    def test_oom_explains_recovery(self):
        self.engine.pipe.side_effect = torch.cuda.OutOfMemoryError("simulated")
        with self.assertRaisesRegex(RuntimeError, "RMBG_PLACEMENT=model"):
            self.engine.inference(self.source)


class LoadingTests(unittest.TestCase):
    def setUp(self):
        self.transformer = Mock()
        self.pipe = Mock(hf_device_map={"transformer": 0, "text_encoder": 1, "vae": 1})
        self.auto_model = Mock()
        self.auto_model.from_pretrained.return_value = self.transformer
        self.pipeline_class = Mock()
        self.pipeline_class.from_pretrained.return_value = self.pipe
        self.dispatch = Mock(return_value=self.transformer)
        self.download = Mock(side_effect=lambda repo, name, **kwargs: f"/cache/{name}")
        self.gated_error = type("GatedRepoError", (Exception,), {})
        modules = {
            "accelerate": types.SimpleNamespace(dispatch_model=self.dispatch),
            "diffusers": types.SimpleNamespace(AutoModel=self.auto_model, BriaFibo2Pipeline=self.pipeline_class),
            "huggingface_hub": types.SimpleNamespace(hf_hub_download=self.download),
            "huggingface_hub.errors": types.SimpleNamespace(GatedRepoError=self.gated_error),
        }
        for context in (
            patch.dict(sys.modules, modules),
            patch("torch.cuda.is_available", return_value=True),
            patch("torch.cuda.device_count", return_value=2),
        ):
            context.start()
            self.addCleanup(context.stop)

    def test_two_gpu_map_dispatches_preloaded_transformer(self):
        RMBG3()
        self.auto_model.from_pretrained.assert_called_once_with(
            MODEL_ID, subfolder="transformer", dtype=torch.bfloat16
        )
        options = self.pipeline_class.from_pretrained.call_args
        self.assertEqual(options.args, (BASE_ID,))
        self.assertEqual(options.kwargs["device_map"], "balanced")
        self.assertEqual(options.kwargs["max_memory"], {0: "21GiB", 1: "21GiB"})
        self.dispatch.assert_called_once_with(self.transformer, device_map={"": 0}, force_hooks=True)
        self.pipe.to.assert_not_called()
        self.pipe.vae.enable_tiling.assert_called_once()
        self.assertEqual(self.download.call_count, 2)

    def test_offload_does_not_move_whole_pipeline_to_cuda(self):
        for mode, method in (("model", "enable_model_cpu_offload"), ("sequential", "enable_sequential_cpu_offload")):
            with self.subTest(mode=mode):
                self.pipe.reset_mock()
                RMBG3(device="cuda:1", placement=mode)
                getattr(self.pipe, method).assert_called_once_with(gpu_id=1)
                self.pipe.to.assert_not_called()
                self.assertNotIn("device_map", self.pipeline_class.from_pretrained.call_args.kwargs)

    def test_single_gpu_requires_explicit_offload(self):
        with patch("torch.cuda.device_count", return_value=1), self.assertRaisesRegex(RuntimeError, "two visible GPUs"):
            RMBG3()
        self.auto_model.from_pretrained.assert_not_called()

    def test_cpu_rejected_before_download(self):
        with patch("torch.cuda.is_available", return_value=False), self.assertRaisesRegex(RuntimeError, "CUDA-enabled"):
            RMBG3()
        self.download.assert_not_called()

    def test_gate_error_names_both_repositories(self):
        self.download.side_effect = self.gated_error("denied")
        with self.assertRaisesRegex(RuntimeError, "RMBG-3.0 AND briaai/Fibo-2.0-edit-turbo"):
            RMBG3()
        self.auto_model.from_pretrained.assert_not_called()

    def test_cpu_assignment_is_not_silent(self):
        self.pipe.hf_device_map = {"transformer": "cpu", "text_encoder": 1, "vae": 0}
        with self.assertRaisesRegex(RuntimeError, "does not fit"):
            RMBG3()

    def test_environment_configuration(self):
        with patch.dict(os.environ, {"RMBG_PLACEMENT": "model", "RMBG_DEVICE": "cuda:1", "RMBG_SEED": "42"}):
            engine = RMBG3.from_environment()
        self.assertEqual(engine.seed, 42)
        self.pipe.enable_model_cpu_offload.assert_called_once_with(gpu_id=1)


class WorkerTests(unittest.TestCase):
    def test_loads_once_and_passes_existing_parameters(self):
        # Stub just Celery registration; exercise the real task and file handling.
        app = types.SimpleNamespace(task=lambda **kwargs: lambda function: function)
        with patch.dict(sys.modules, {"AnalysisEngine.celerys": types.SimpleNamespace(app=app)}):
            sys.modules.pop("WebAnalyzer.tasks", None)
            tasks = importlib.import_module("WebAnalyzer.tasks")
        engine = Mock()
        engine.inference.return_value = [Image.new("RGBA", (2, 3))]
        try:
            with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temporary, patch.object(RMBG3, "from_environment", return_value=engine) as load:
                filename = Path(temporary) / "한글-image.png"
                Image.new("RGB", (2, 3)).save(filename)
                for _ in range(2):
                    result = tasks.analyzer_by_image(str(filename), 2, -1, True)
                    self.assertEqual(result[0].size, (2, 3))
                load.assert_called_once()
                self.assertEqual(engine.inference.call_args.args[1], {
                    "mask_blur": 2, "mask_offset": -1, "invert_output": True,
                })
                tasks.get_analyzer.cache_clear()
                with self.assertRaises(FileNotFoundError):
                    tasks.analyzer_by_image(str(filename.with_name("missing.png")))
                load.assert_called_once()
        finally:
            sys.modules.pop("WebAnalyzer.tasks", None)


if __name__ == "__main__":
    unittest.main()
