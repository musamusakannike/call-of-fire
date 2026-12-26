"""Uniform-grid SpatialHash and generic ObjectPool for high-entity performance."""

from __future__ import annotations

from typing import Callable, Generic, Iterable, TypeVar

T = TypeVar("T")


class SpatialHash(Generic[T]):
    """Uniform 2D spatial hash for O(1) broad-phase collision queries."""

    def __init__(self, cell_size: float = 128.0) -> None:
        self.cell_size = float(cell_size)
        self.inv_cell = 1.0 / self.cell_size
        self.cells: dict[tuple[int, int], list[T]] = {}

    def clear(self) -> None:
        self.cells.clear()

    def insert(self, item: T, x: float, y: float, radius: float = 0.0) -> None:
        inv = self.inv_cell
        min_cx = int((x - radius) * inv)
        max_cx = int((x + radius) * inv)
        min_cy = int((y - radius) * inv)
        max_cy = int((y + radius) * inv)
        cells = self.cells
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = cells.get((cx, cy))
                if bucket is None:
                    cells[(cx, cy)] = [item]
                else:
                    bucket.append(item)

    def query_radius(self, x: float, y: float, radius: float) -> list[T]:
        inv = self.inv_cell
        min_cx = int((x - radius) * inv)
        max_cx = int((x + radius) * inv)
        min_cy = int((y - radius) * inv)
        max_cy = int((y + radius) * inv)
        cells = self.cells
        found: list[T] = []
        seen: set[int] = set()
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = cells.get((cx, cy))
                if not bucket:
                    continue
                for item in bucket:
                    oid = id(item)
                    if oid not in seen:
                        seen.add(oid)
                        found.append(item)
        return found


class ObjectPool(Generic[T]):
    """Simple reusable object pool to avoid per-frame allocations."""

    def __init__(self, factory: Callable[[], T], prealloc: int = 0) -> None:
        self._factory = factory
        self._free: list[T] = [factory() for _ in range(prealloc)]
        self.active: list[T] = []

    def acquire(self) -> T:
        obj = self._free.pop() if self._free else self._factory()
        self.active.append(obj)
        return obj

    def release_where(self, is_alive: Callable[[T], bool]) -> None:
        still_alive: list[T] = []
        free = self._free
        for obj in self.active:
            if is_alive(obj):
                still_alive.append(obj)
            else:
                free.append(obj)
        self.active = still_alive

    def clear(self) -> None:
        self._free.extend(self.active)
        self.active.clear()

    def __iter__(self) -> Iterable[T]:
        return iter(self.active)

    def __len__(self) -> int:
        return len(self.active)
