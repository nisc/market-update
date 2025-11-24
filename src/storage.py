import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

# Get project root directory (parent of src/)
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_FILE = DATA_DIR / "news_cache.json"


def ensure_data_dir():
    """Ensure the data directory exists."""
    DATA_DIR.mkdir(exist_ok=True)


def save_data(data: Dict) -> None:
    """
    Save news data to a JSON file.
    Handles datetime serialization.
    """
    ensure_data_dir()

    # Create a copy to avoid modifying the session state in place during serialization
    serializable_data = data.copy()

    # Convert datetime objects to ISO format strings
    if "timestamp" in serializable_data and isinstance(
        serializable_data["timestamp"], datetime
    ):
        serializable_data["timestamp"] = serializable_data["timestamp"].isoformat()

    try:
        with open(str(CACHE_FILE), "w") as f:
            json.dump(serializable_data, f, indent=2)
    except Exception as e:
        print(f"Error saving data: {e}")


def load_data() -> Optional[Dict]:
    """
    Load news data from the JSON file.
    Restores datetime objects.
    """
    if not CACHE_FILE.exists():
        return None

    try:
        with open(str(CACHE_FILE), "r") as f:
            data = json.load(f)

        # Restore datetime objects
        if "timestamp" in data and isinstance(data["timestamp"], str):
            try:
                data["timestamp"] = datetime.fromisoformat(data["timestamp"])
            except ValueError:
                pass  # Keep as string if parsing fails

        return data
    except json.JSONDecodeError as e:
        print(f"Error: Corrupted JSON in cache file: {e}")
        print(f"Deleting corrupted cache file: {CACHE_FILE}")
        try:
            CACHE_FILE.unlink()
        except Exception as remove_error:
            print(f"Could not delete corrupted file: {remove_error}")
        return None
    except Exception as e:
        print(f"Error loading data: {e}")
        return None
