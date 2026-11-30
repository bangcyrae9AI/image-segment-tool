# -*- coding: utf-8 -*-
from functools import lru_cache
from PIL import Image
from AnalysisEngine.celerys import app


@lru_cache(maxsize=1)
def get_analyzer():
    # Large model downloads/initialization exceed Celery worker_process_init's
    # time budget. Load once, inside the worker's first task, after forking.
    from model.RMBG_3_0.main import RMBG3
    return RMBG3.from_environment()


@app.task(acks_late=True, queue='WebAnalyzer', routing_key='webanalyzer_tasks')
def analyzer_by_image(file_path, mask_blur=0, mask_offset=0, invert_output=False):
    parameters = {
        'mask_blur': mask_blur,
        'mask_offset': mask_offset,
        'invert_output': invert_output
    }
    with Image.open(file_path) as image:
        image.load()
        return get_analyzer().inference(image, parameters)
