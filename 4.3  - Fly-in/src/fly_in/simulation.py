"""Replay the planned paths turn by turn."""

from __future__ import annotations

from graph import PathFinder
from models import Connection, Drone, SimulationMap, Zone


class SimulationEngine:
    """Move the drones according to their planned paths."""

    def __init__(self, sim_map: SimulationMap,
                 pathfinder: PathFinder) -> None:
        """Plan every drone before the first turn."""
        self.sim_map = sim_map
        self.turn_count = 0
        # turn -> drone id -> (zone, connection, still in transit)
        self.schedule: dict[
            int, dict[int, tuple[Zone, Connection, bool]]] = {}
        for drone in sim_map.drones:
            previous = 0
            for turn, zone, link in pathfinder.find_path():
                if link is not None:
                    for t in range(previous + 1, turn + 1):
                        moves = self.schedule.setdefault(t, {})
                        moves[drone.drone_id] = (zone, link, t < turn)
                previous = turn

    def is_finished(self) -> bool:
        """Tell if every drone has been delivered."""
        return all(drone.delivered for drone in self.sim_map.drones)

    def _apply(self, drone: Drone, zone: Zone, link: Connection,
               in_transit: bool) -> str:
        """Update one drone and return its movement in output format."""
        drone.is_in_transit = in_transit
        drone.in_transit_connection = link if in_transit else None
        drone.transit_target = zone if in_transit else None
        if in_transit:
            return f"{drone.Id}-{link.name}"
        drone.current_zone = zone
        drone.delivered = zone.is_end
        return f"{drone.Id}-{zone.name}"

    def step(self) -> str:
        """Play one turn and return its output line."""
        self.turn_count += 1
        moves = self.schedule.get(self.turn_count, {})
        return " ".join(
            self._apply(drone, *moves[drone.drone_id])
            for drone in self.sim_map.drones if drone.drone_id in moves
        )

    def run(self, max_turn: int = 10000) -> list[str]:
        """Play the whole simulation and return one line per turn."""
        history: list[str] = []
        while not self.is_finished():
            if self.turn_count >= max_turn:
                raise RuntimeError(f"More than {max_turn} turns")
            history.append(self.step())
        return history