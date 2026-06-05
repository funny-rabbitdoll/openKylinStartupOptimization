from __future__ import annotations

from collections import deque


class DependencyGraph:
    def __init__(self, edges: dict[str, list[str]]) -> None:
        self.edges = edges

    def dependencies_of(self, unit: str) -> list[str]:
        return self.edges.get(unit, [])

    def reachable_from(self, root: str, limit: int = 200) -> set[str]:
        seen: set[str] = set()
        queue: deque[str] = deque([root])
        while queue and len(seen) < limit:
            unit = queue.popleft()
            if unit in seen:
                continue
            seen.add(unit)
            queue.extend(self.edges.get(unit, []))
        return seen

