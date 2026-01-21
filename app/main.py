import os
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI()

# Mount static files
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

class FileInfo(BaseModel):
    name: str
    path: str
    is_dir: bool
    size: int  # in bytes
    size_str: str

def get_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    elif path.is_dir():
        total = 0
        try:
            for entry in os.scandir(path):
                if entry.is_file():
                    total += entry.stat().st_size
                elif entry.is_dir():
                    total += get_size(Path(entry.path))
        except (PermissionError, OSError):
            pass
        return total
    return 0

def format_size(size: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"

@app.get("/", response_class=HTMLResponse)
async def read_index():
    index_file = static_dir / "index.html"
    if index_file.exists():
        return index_file.read_text(encoding="utf-8")
    return "<h1>Frontend index.html not found</h1>"

@app.get("/api/list", response_model=List[FileInfo])
async def list_files(path: str = Query(default=str(Path.home()))):
    target_path = Path(path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="Path not found")
    
    items = []
    try:
        for entry in os.scandir(target_path):
            item_path = Path(entry.path)
            size = get_size(item_path)
            items.append(FileInfo(
                name=entry.name,
                path=str(item_path.absolute()),
                is_dir=entry.is_dir(),
                size=size,
                size_str=format_size(size)
            ))
    except (PermissionError, OSError) as e:
        raise HTTPException(status_code=403, detail=str(e))
    
    # Sort by size descending
    items.sort(key=lambda x: x.size, reverse=True)
    return items

@app.delete("/api/delete")
async def delete_item(path: str):
    target_path = Path(path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="Path not found")
    
    try:
        if target_path.is_file():
            target_path.unlink()
        elif target_path.is_dir():
            shutil.rmtree(target_path)
        return {"status": "success", "message": f"Deleted {path}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
