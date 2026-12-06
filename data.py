from functools import lru_cache
from pathlib import Path
import json

DATA_FILE = Path(__file__).parent / "places.json"


@lru_cache(maxsize=1)
def load_places() -> tuple[dict, ...]:
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise RuntimeError(f"Файл данных не найден: {DATA_FILE}") from None
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Битый JSON в {DATA_FILE}: {e}") from None

    if "places" not in data:
        raise RuntimeError("В places.json нет ключа 'places'")
    return tuple(data["places"])


def get_top(n: int = 10) -> list[dict]:
    return sorted(load_places(), key=lambda p: p["rating"], reverse=True)[:n]


def get_by_id(place_id: int) -> dict | None:
    return next((p for p in load_places() if p["id"] == place_id), None)


def get_categories() -> list[str]:
    """Уникальные категории из places.json, отсортированные по алфавиту."""
    cats = {p.get("category") for p in load_places()}
    cats.discard(None)
    return sorted(cats)


def get_by_category(category: str) -> list[dict]:
    return [p for p in load_places() if p.get("category") == category]