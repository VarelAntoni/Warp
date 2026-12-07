import os

# Disable Gradio SSR so custom FastAPI routes ('/', '/health', '/api/analyze') work cleanly.
os.environ.setdefault("GRADIO_SSR_MODE", "false")

try:
    import spaces
except ImportError:
    class _SpacesStub:
        @staticmethod
        def GPU(fn=None, **_kwargs):
            return fn if fn is not None else (lambda f: f)

    spaces = _SpacesStub()

import gradio as gr
from fastapi.middleware.cors import CORSMiddleware

from main import (
    ALLOWED_ORIGIN_REGEX,
    ALLOWED_ORIGINS,
    init_services,
    router,
)

app = gr.Server(title="Warp AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(router)


@app.api(name="ping_gpu")
@spaces.GPU
def ping_gpu(text: str = "ok") -> str:
    return f"Warp ZeroGPU ready: {text}"


if __name__ == "__main__":
    init_services()
    app.launch()
