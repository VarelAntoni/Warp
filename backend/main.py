import base64
import io
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
from google import genai
from PIL import Image
from pydantic import BaseModel, Field
from ultralytics import YOLO

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("warp.backend")

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(os.getenv("YOLO_MODEL_PATH", str(BASE_DIR / "lapor_cepat_model.pt")))
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://warp1.up.railway.app",
)
ALLOWED_ORIGINS = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
ALLOWED_ORIGIN_REGEX = os.getenv("ALLOWED_ORIGIN_REGEX", r"https://.*\.vercel\.app")

yolo_model: YOLO | None = None
genai_client: genai.Client | None = None


class DamageAnalysis(BaseModel):
    description: str = Field(
        description=(
            "Deskripsi singkat mengenai kerusakan pada fasilitas umum dalam Bahasa Indonesia, "
            "diakhiri kalimat: 'Tingkat kerusakan: [Ringan/Sedang/Berat/Tidak ada kerusakan]'."
        )
    )
    damage_level: Literal["Ringan", "Sedang", "Berat", "Tidak ada kerusakan"] = Field(
        description="Tingkat keparahan kerusakan pada gambar."
    )


def init_services() -> None:
    global yolo_model, genai_client

    if yolo_model is None:
        if MODEL_PATH.exists():
            try:
                yolo_model = YOLO(str(MODEL_PATH))
                logger.info("Loaded YOLO model from %s", MODEL_PATH)
            except Exception as exc:
                logger.exception("Failed to load YOLO model: %s", exc)
        else:
            logger.error("YOLO model file not found at %s", MODEL_PATH)

    if genai_client is None:
        if os.getenv("GEMINI_API_KEY"):
            try:
                genai_client = genai.Client()
                logger.info("Initialized Gemini client (model=%s)", GEMINI_MODEL)
            except Exception as exc:
                logger.exception("Failed to initialize Gemini client: %s", exc)
        else:
            logger.warning("GEMINI_API_KEY is not set; /api/analyze will fail until configured.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_services()
    yield


router = APIRouter()


@router.get("/")
@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "message": "Warp FastAPI server is healthy",
        "yolo_loaded": yolo_model is not None,
        "gemini_ready": genai_client is not None,
    }


def _detect_objects(image_bytes: bytes) -> list[str]:
    if yolo_model is None:
        init_services()
    if yolo_model is None:
        raise RuntimeError("Model YOLO belum siap.")

    img = Image.open(io.BytesIO(image_bytes))
    # Run explicitly on CPU so ZeroGPU startup/outside-@spaces.GPU never triggers CUDA errors.
    results = yolo_model(img, device="cpu")
    detected_objects: list[str] = []
    for result in results:
        for box in result.boxes:
            class_id = int(box.cls[0])
            label_name = result.names[class_id]
            detected_objects.append(label_name)
    return detected_objects


def _reverse_geocode(latitude: float, longitude: float) -> str | None:
    """Resolve coordinates into a concise Indonesian area name via Nominatim."""
    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "jsonv2",
                "lat": latitude,
                "lon": longitude,
                "zoom": 16,
                "accept-language": "id",
            },
            headers={"User-Agent": "WarpPublicReportApp/2.0"},
            timeout=4.0,
        )
        resp.raise_for_status()
        data = resp.json()
        addr = data.get("address") or {}
        parts = [
            addr.get("road") or addr.get("neighbourhood") or addr.get("suburb"),
            addr.get("village") or addr.get("city_district") or addr.get("district"),
            addr.get("city") or addr.get("town") or addr.get("county"),
        ]
        cleaned = [p for p in parts if p]
        if cleaned:
            return ", ".join(dict.fromkeys(cleaned))
        return data.get("display_name")
    except Exception as exc:
        logger.warning("Reverse geocode failed for (%s, %s): %s", latitude, longitude, exc)
        return None


def _analyze_with_gemini(
    image_bytes: bytes,
    mime_type: str,
    detected_labels: list[str],
    location_name: str | None = None,
    event_date: str | None = None,
    event_time: str | None = None,
) -> DamageAnalysis:
    if genai_client is None:
        init_services()
    if genai_client is None:
        raise RuntimeError("Klien Gemini belum terinisialisasi (GEMINI_API_KEY belum diset).")

    context_lines = []
    if location_name:
        context_lines.append(f"- Daerah/lokasi kejadian: {location_name}")
    if event_date:
        context_lines.append(f"- Tanggal kejadian: {event_date}")
    if event_time:
        context_lines.append(f"- Jam kejadian: pukul {event_time} WIB")
    context_block = "\n".join(context_lines) if context_lines else "- Konteks lokasi/waktu tidak disertakan."

    encoded_image = base64.b64encode(image_bytes).decode("utf-8")
    prompt = (
        "Anda adalah AI yang membantu melaporkan kerusakan fasilitas umum.\n"
        f"Input hasil deteksi YOLO: {detected_labels}.\n"
        f"Konteks kejadian:\n{context_block}\n"
        "Tugas:\n"
        "1. Buat deskripsi singkat, natural, dan jelas mengenai kerusakan pada gambar dalam Bahasa Indonesia.\n"
        "2. Jika daerah/lokasi dan/atau jam kejadian tersedia pada konteks kejadian, "
        "sebutkan secara alami di dalam kalimat deskripsi (misalnya: '...di sekitar [daerah] pada pukul [jam] WIB...').\n"
        "3. Akhiri deskripsi dengan kalimat persis berformat: "
        '"Tingkat kerusakan: [Ringan/Sedang/Berat/Tidak ada kerusakan]".\n'
        "4. Isi field damage_level sesuai pilihan yang sama."
    )

    fallback_models = list(dict.fromkeys([GEMINI_MODEL, "gemini-4-hydrogen"]))
    last_exc: Exception | None = None
    interaction = None

    for model_name in fallback_models:
        try:
            interaction = genai_client.interactions.create(
                model=model_name,
                input=[
                    {"type": "image", "data": encoded_image, "mime_type": mime_type},
                    {"type": "text", "text": prompt},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": DamageAnalysis.model_json_schema(),
                },
            )
            break
        except Exception as exc:
            last_exc = exc
            logger.warning("Gemini model %s failed (%s), trying next fallback...", model_name, exc)

    if interaction is None:
        raise last_exc or RuntimeError("Semua model Gemini gagal merespons.")

    if not interaction.output_text:
        raise RuntimeError("Gemini tidak mengembalikan output teks.")

    return DamageAnalysis.model_validate_json(interaction.output_text)


@router.post("/api/analyze")
async def analyze_image(
    image: UploadFile = File(...),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    event_date: str | None = Form(None),
    event_time: str | None = Form(None),
):
    if not image:
        return JSONResponse(status_code=400, content={"error": "File gambar dibutuhkan."})

    image_bytes = await image.read()
    if not image_bytes:
        return JSONResponse(status_code=400, content={"error": "File gambar kosong."})

    mime_type = image.content_type or "image/jpeg"
    if not mime_type.startswith("image/"):
        return JSONResponse(status_code=400, content={"error": "File harus berupa gambar."})

    try:
        detected_labels = _detect_objects(image_bytes)
        logger.info("YOLO detections: %s", detected_labels)

        location_name = None
        if latitude is not None and longitude is not None:
            location_name = _reverse_geocode(latitude, longitude)
            logger.info("Resolved location: %s", location_name)

        analysis = _analyze_with_gemini(
            image_bytes,
            mime_type,
            detected_labels,
            location_name=location_name,
            event_date=event_date,
            event_time=event_time,
        )
        return {
            "detections": detected_labels,
            "description": analysis.description,
            "damage_level": analysis.damage_level,
            "location_name": location_name,
        }
    except Exception as exc:
        logger.exception("Error on /api/analyze: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": f"Gagal menganalisis gambar: {exc}"},
        )


app = FastAPI(
    title="Warp AI Backend",
    description="Unified FastAPI backend for YOLO damage detection and Gemini description generation.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(router)
