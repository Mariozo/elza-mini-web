from pathlib import Path
from fastapi.staticfiles import StaticFiles
from web.server import app  # izmanto jau esošo FastAPI app
static_dir = Path(__file__).parent / "static"
app.mount("/ui", StaticFiles(directory=static_dir, html=True), name="ui")
