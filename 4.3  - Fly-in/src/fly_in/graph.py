import heapq
from collections import Counter

from models import Connection, SimulationMap, Zone, ZoneType

# (arrival turn, zone reached, connection used or None when waiting)
Step = tuple[int, Zone, Connection | None]


class PathFinder:
    """Compute distances and plan one path per drone."""

    def __init__(self, sim_map: SimulationMap,
                 max_turn: int = 10000) -> None:
        """Compute the distances and start with no reservation."""
        self.sim_map = sim_map
        self.max_turn = max_turn
        # (zone or connection name, turn) -> number of drones booked
        self.zone_bookings: Counter[tuple[str, int]] = Counter()
        self.link_bookings: Counter[tuple[str, int]] = Counter()
        self.distances: dict[str, tuple[int, int]] = {}
        self._compute_distances_from_end()

    def _compute_distances_from_end(self) -> None:
        """Run Dijkstra backwards from the end zone."""
        end = self.sim_map.end_hub
        self.distances = {end.name: (0, 0)}
        heap: list[tuple[int, int, str, Zone]] = [(0, 0, end.name, end)]

        while heap:
            turns, priority_score, _, current = heapq.heappop(heap)
            if (turns, priority_score) > self.get_distance(current):
                continue

            step_turns = current.zone_type.movement_cost
            step_priority = -1 if current.zone_type is ZoneType.PRIORITY else 0

            for neighbor, _ in current.get_neighbors():
                new_score = (turns + step_turns,
                             priority_score + step_priority)
                if new_score < self.distances.get(neighbor.name, (10**9, 0)):
                    self.distances[neighbor.name] = new_score
                    heapq.heappush(heap, (new_score[0], new_score[1],
                                          neighbor.name, neighbor))

    def get_distance(self, zone: Zone) -> tuple[int, int]:
        """Return (turns, priority score) from a zone to the end."""
        return self.distances.get(zone.name, (10**9, 0))

    def _zone_is_free(self, zone: Zone, turn: int) -> bool:
        """Tell if one more drone can be in the zone at the end of turn."""
        if zone.has_unlimited_capacity:
            return True
        return self.zone_bookings[zone.name, turn] < zone.max_drones

    def _link_is_free(self, link: Connection, turn: int) -> bool:
        """Tell if one more drone can enter the connection at turn."""
        return self.link_bookings[link.name, turn] < link.max_link_capacity

    def _book(self, path: list[Step]) -> None:
        """Reserve everything a path uses."""
        previous = 0
        for turn, zone, link in path:
            self.zone_bookings[zone.name, turn] += 1
            if link is not None:
                # the connection is freed on the arrival turn
                self.link_bookings[link.name, previous + 1] += 1
            previous = turn

    def find_path(self) -> list[Step]:
        """Find the earliest path for one more drone and book it."""
        start = self.sim_map.start_hub
        count = 0
        # (estimated arrival, -priority zones, order, turn, zone, path)
        heap: list[tuple[int, int, int, int, Zone, list[Step]]] = [
            (self.get_distance(start)[0], 0, 0, 0, start, [])
        ]
        seen: set[tuple[str, int]] = set()

        while heap:
            _, priority, _, turn, zone, path = heapq.heappop(heap)
            if zone.is_end:
                self._book(path)
                return path
            if (zone.name, turn) in seen or turn >= self.max_turn:
                continue
            seen.add((zone.name, turn))

            options: list[tuple[Zone, Connection | None]] = [(zone, None)]
            options.extend(zone.get_neighbors())
            for target, link in options:
                cost = 1 if link is None else target.zone_type.movement_cost
                arrival = turn + cost
                if not self._zone_is_free(target, arrival):
                    continue
                if (link is not None
                        and not self._link_is_free(link, turn + 1)):
                    continue
                bonus = int(link is not None
                            and target.zone_type is ZoneType.PRIORITY)
                count += 1
                estimate = arrival + self.get_distance(target)[0]
                heapq.heappush(heap, (
                    estimate, priority - bonus, count, arrival, target,
                    path + [(arrival, target, link)]))
        raise RuntimeError("No path found within the turn limit")