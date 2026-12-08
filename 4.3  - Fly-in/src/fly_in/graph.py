import heapq
from models import SimulationMap, Zone, ZoneType

class PathFinder:
    def __init__(self, sim_map: SimulationMap) -> None:
        self.sim_map = sim_map
        self.distances: dict[str, tuple[int, int]] = {}
        self._compute_distances_from_end()

    def _compute_distances_from_end(self) -> None:
        end = self.sim_map.end_hub
        self.distances = {end.name: (0, 0)}
        heap: list[tuple[int, int, str, Zone]] = [(0, 0, end.name, end)]

        while heap:
            turns, priority_score, _, current = heapq.heappop(heap)
            if (turns, priority_score) > self.distances.get(current.name, (10**9, 0)):
                continue

            step_turns = current.zone_type.movement_cost
            step_priority = -1 if current.zone_type is ZoneType.PRIORITY else 0

            for neighbor, _ in current.get_neighbors():
                new_score = (turns + step_turns, priority_score + step_priority)
                if new_score < self.distances.get(neighbor.name, (10**9, )):
                    self.distances[neighbor.name] = new_score
                    heapq.heappush(heap, (new_score[0], new_score[1], neighbor.name, neighbor))

    def get_distance(self, zone: Zone) -> tuple[int, int]:
        return self,self.distances.get(zone.name, (10**9, 0))

