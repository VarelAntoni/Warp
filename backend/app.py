import os

import gradio as gr
import uvicorn

from main import app


def _space_status() -> str:
    return (
        "Warp FastAPI Backend aktif.\n"
        "- Health check: GET /health\n"
        "- Damage analysis API: POST /api/analyze"
    )


demo = gr.Interface(
    fn=lambda _: _space_status(),
    inputs=gr.Textbox(label="Status Check", value="Check API", interactive=False),
    outputs=gr.Textbox(label="Warp Backend Status"),
    title="Warp AI Backend (FastAPI + YOLO + Gemini)",
    description="Backend API aktif. Endpoint utama untuk frontend Vercel: POST /api/analyze dan GET /health.",
)

app = gr.mount_gradio_app(app, demo, path="/gradio")

if __name__ == "__main__":
    port = int(os.getenv("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port)
