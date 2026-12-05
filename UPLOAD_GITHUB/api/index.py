"""Vercel Serverless & Local ASGI Backend cho Data Analytics Agent (DA301 - Đề 07).

Sử dụng Starlette nhẹ, chạy trực tiếp bằng Python + Decimal trên /tmp/ (không sửa dữ liệu gốc).
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent_orchestrator import run_agent_pipeline  # noqa: E402


def resolve_input_dir() -> Path:
    """Tìm thư mục chứa dữ liệu gốc (ưu tiên Du_lieu/De_07 nếu có, mặc định PROJECT_ROOT)."""
    candidate = PROJECT_ROOT / "Du_lieu" / "De_07"
    if (candidate / "source_A.csv").is_file():
        return candidate
    return PROJECT_ROOT


def resolve_output_dir() -> Path:
    """Thư mục ghi kết quả tách biệt trên /tmp để tương thích Vercel Serverless Read-Only FS."""
    env_out = os.environ.get("AGENT_OUTPUT_DIR")
    if env_out:
        out = Path(env_out)
    else:
        out = Path(tempfile.gettempdir()) / "da301_de07_agent_outputs"
    out.mkdir(parents=True, exist_ok=True)
    return out


ALLOWED_ARTIFACTS: dict[str, tuple[str, str]] = {
    "clean.csv": ("data/clean.csv", "text/csv; charset=utf-8"),
    "quarantine.csv": ("data/quarantine.csv", "text/csv; charset=utf-8"),
    "duplicates.csv": ("data/duplicates.csv", "text/csv; charset=utf-8"),
    "kpi_summary.csv": ("data/kpi_summary.csv", "text/csv; charset=utf-8"),
    "near_expiry_comparison.csv": ("data/near_expiry_comparison.csv", "text/csv; charset=utf-8"),
    "q3_q4_contribution_category.csv": ("data/q3_q4_contribution_category.csv", "text/csv; charset=utf-8"),
    "q3_q4_contribution_store.csv": ("data/q3_q4_contribution_store.csv", "text/csv; charset=utf-8"),
    "run_log.json": ("logs/run_log.json", "application/json; charset=utf-8"),
}


async def health(request) -> JSONResponse:
    in_dir = resolve_input_dir()
    out_dir = resolve_output_dir()
    return JSONResponse(
        {
            "status": "ok",
            "service": "DA301 De 07 Data Analytics Agent",
            "input_dir": str(in_dir),
            "output_dir": str(out_dir),
            "has_source_a": (in_dir / "source_A.csv").is_file(),
            "has_source_b": (in_dir / "source_B.csv").is_file(),
            "has_replay_batch": (in_dir / "replay_batch.csv").is_file(),
        }
    )


async def api_run(request) -> JSONResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    mode = "full_2025"
    uploaded_bytes: bytes | None = None
    uploaded_filename: str | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        mode = str(form.get("mode") or "full_2025").strip()
        upload = form.get("file")
        if upload is not None and hasattr(upload, "read"):
            uploaded_filename = getattr(upload, "filename", None) or "uploaded.csv"
            uploaded_bytes = await upload.read()
            if len(uploaded_bytes) == 0:
                uploaded_bytes = None
    else:
        try:
            body = await request.json()
            if isinstance(body, dict):
                mode = str(body.get("mode") or "full_2025").strip()
        except Exception:
            pass

    result = run_agent_pipeline(
        mode=mode,
        input_dir=resolve_input_dir(),
        output_dir=resolve_output_dir(),
        uploaded_file_bytes=uploaded_bytes,
        uploaded_filename=uploaded_filename,
        web_mode=True,
    )
    status_code = 200 if result.get("status") == "PASS" else 200
    return JSONResponse(result, status_code=status_code)


async def api_download(request) -> FileResponse | JSONResponse:
    artifact = request.path_params.get("artifact", "")
    if artifact not in ALLOWED_ARTIFACTS:
        return JSONResponse({"error": f"Artifact '{artifact}' không được phép tải."}, status_code=404)

    rel_path, media_type = ALLOWED_ARTIFACTS[artifact]
    file_path = resolve_output_dir() / rel_path
    if not file_path.is_file():
        return JSONResponse(
            {"error": f"Tệp '{artifact}' chưa được tạo. Hãy chạy Agent trước."},
            status_code=404,
        )

    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=artifact,
    )


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/run", api_run, methods=["POST"]),
    Route("/api/download/{artifact:str}", api_download, methods=["GET"]),
]

public_dir = PROJECT_ROOT / "public"
if public_dir.is_dir():
    routes.append(Mount("/", app=StaticFiles(directory=str(public_dir), html=True), name="static"))

app = Starlette(debug=False, routes=routes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
