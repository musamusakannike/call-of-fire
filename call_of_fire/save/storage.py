"""OS user data save system with versioning, atomic writes, and corruption recovery."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
import time
from typing import Any

from call_of_fire.core.config import APP_ID, DEFAULT_SETTINGS, SAVE_VERSION


def get_user_data_dir(override: Path | None = None) -> Path:
    if override is not None:
        override.mkdir(parents=True, exist_ok=True)
        return override
    sys_name = platform.system()
    if sys_name == "Windows":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys_name == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    path = base / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_save_data() -> dict[str, Any]:
    return {
        "version": SAVE_VERSION,
        "settings": copy.deepcopy(DEFAULT_SETTINGS),
        "controls": {},
        "control_profiles": {},
        "story": {
            "unlocked_level": 0,  # 0 = tutorial, 1..12 = story levels
            "stars": {},          # level_id -> int (1..3)
            "best_times": {},     # level_id -> float seconds
            "completed": [],
        },
        "endless_leaderboard": [],  # list of {score, wave, kills, seed, difficulty, date}
    }


class SaveManager:
    """Manages persistent versioned save data with atomic writes and corruption recovery."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = get_user_data_dir(data_dir)
        self.save_path = self.data_dir / "save.json"
        self.backup_path = self.data_dir / "save.json.bak"
        self.crash_log_path = self.data_dir / "crash.log"
        self.recovered_from_corruption = False
        self.data: dict[str, Any] = self.load()

    def load(self) -> dict[str, Any]:
        for path in (self.save_path, self.backup_path):
            if not path.exists():
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    raise ValueError("Root save object is not a dict")
                migrated = self._migrate(raw)
                if path == self.backup_path:
                    self.recovered_from_corruption = True
                return migrated
            except Exception:
                if path == self.save_path:
                    # Quarantine corrupt primary file
                    corrupt_name = self.data_dir / f"save.corrupt.{int(time.time())}.json"
                    try:
                        shutil.copy2(path, corrupt_name)
                    except Exception:
                        pass
                    self.recovered_from_corruption = True
        return default_save_data()

    def _migrate(self, raw: dict[str, Any]) -> dict[str, Any]:
        merged = default_save_data()
        # Deep-merge known top-level sections so new keys get defaults
        if isinstance(raw.get("settings"), dict):
            merged["settings"].update(raw["settings"])
        if isinstance(raw.get("controls"), dict):
            merged["controls"] = raw["controls"]
        if isinstance(raw.get("control_profiles"), dict):
            merged["control_profiles"] = raw["control_profiles"]
        if isinstance(raw.get("story"), dict):
            merged["story"].update(raw["story"])
        if isinstance(raw.get("endless_leaderboard"), list):
            merged["endless_leaderboard"] = raw["endless_leaderboard"][:50]
        merged["version"] = SAVE_VERSION
        return merged

    def save(self) -> None:
        self.data["version"] = SAVE_VERSION
        payload = json.dumps(self.data, indent=2, sort_keys=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        # Keep previous valid file as backup
        if self.save_path.exists():
            try:
                shutil.copy2(self.save_path, self.backup_path)
            except Exception:
                pass
        # Atomic write via temp file in same directory + os.replace
        fd, tmp_name = tempfile.mkstemp(prefix="save_", suffix=".tmp", dir=str(self.data_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, self.save_path)
        except Exception:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except Exception:
                    pass
            raise

    @property
    def settings(self) -> dict[str, Any]:
        return self.data["settings"]

    def record_story_clear(self, level_index: int, level_id: str, stars: int, elapsed: float) -> None:
        story = self.data["story"]
        story["unlocked_level"] = max(int(story.get("unlocked_level", 0)), level_index + 1)
        prev_stars = int(story["stars"].get(level_id, 0))
        story["stars"][level_id] = max(prev_stars, max(1, min(3, stars)))
        prev_time = story["best_times"].get(level_id)
        if prev_time is None or elapsed < prev_time:
            story["best_times"][level_id] = round(elapsed, 2)
        if level_id not in story["completed"]:
            story["completed"].append(level_id)
        self.save()

    def record_endless_run(
        self, score: int, wave: int, kills: int, seed: int, difficulty: str
    ) -> None:
        board: list[dict[str, Any]] = self.data["endless_leaderboard"]
        board.append(
            {
                "score": int(score),
                "wave": int(wave),
                "kills": int(kills),
                "seed": int(seed),
                "difficulty": difficulty,
                "date": time.strftime("%Y-%m-%d %H:%M"),
            }
        )
        board.sort(key=lambda r: (r["score"], r["wave"]), reverse=True)
        self.data["endless_leaderboard"] = board[:20]
        self.save()
