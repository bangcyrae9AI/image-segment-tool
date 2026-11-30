"""Run a real model smoke test independently of Django, Celery and the database."""

import argparse
from pathlib import Path

from PIL import Image

from .main import RMBG3


def main():
    parser = argparse.ArgumentParser(description="Remove an image background with RMBG 3.0.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mask-blur", type=float, default=0)
    parser.add_argument("--mask-offset", type=int, default=0)
    parser.add_argument("--invert-output", action="store_true")
    args = parser.parse_args()
    # Read input before loading any weights, to fail quickly on an invalid path.
    with Image.open(args.input) as image:
        image.load()
        engine = RMBG3.from_environment()
        output = engine.inference(image, vars(args))[0]
    output.save(args.output, format="PNG")
    print(f"Saved RMBG 3.0 result: {args.output} ({output.width}x{output.height}, RGBA)")


if __name__ == "__main__":
    main()
