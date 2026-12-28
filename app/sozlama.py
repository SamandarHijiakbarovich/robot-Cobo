"""Ma'lumotlar papkasi va xodim sozlamalari (tuman, GPS)."""
import json
import os
from pathlib import Path


def data_papka() -> Path:
    if os.environ.get("KOBO_DATA"):
        return Path(os.environ["KOBO_DATA"])
    if os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "KoboRobot"
    return Path.home() / ".kobo-robot"


def oqish(papka: Path) -> dict:
    f = papka / "sozlamalar.json"
    d = {"tuman_kod": "", "lat": None, "lon": None}
    if f.exists():
        d.update(json.loads(f.read_text(encoding="utf-8")))
    return d


def yozish(papka: Path, tuman_kod: str, lat: float, lon: float):
    papka.mkdir(parents=True, exist_ok=True)
    (papka / "sozlamalar.json").write_text(
        json.dumps({"tuman_kod": tuman_kod, "lat": lat, "lon": lon}, ensure_ascii=False), encoding="utf-8")
