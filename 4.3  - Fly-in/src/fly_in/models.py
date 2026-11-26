from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from collections import deque


class ZoneType(Enum):
    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    @property
    def movement_cost(self) -> int:
        if self is ZoneType.RESTRICTED:
            return 2
        return 1


@dataclass
class Zone:
    name: str
    x: int
    y: int
    zone_type: ZoneType.NORMAL
    color: str | None = None
    max_drones: int = 1
    is_start: bool = False
    is_end: bool = False
    connections: list[Connection] = field(default_factory=list, repr=False)

    @property
    def has_unlimited_capacity(self) -> bool:
        return self.is_start or self.is_end

    def can_accept(self, current_drones_count: int) -> bool:
        if self.zone_type is ZoneType.BLOCKED:
            return False

        if self.has_unlimited_capacity:
            return True

        return current_drones_count < self.max_drones

    def add_connection(self, connection: Connection) -> None:
        self.connections.append(connection)

    def get_neighbors(self) -> list[tuple[Zone, Connection]]:
        neighbors: list[tuple[Zone, Connection]] = []
        for connection in self.connections:
            other = connection.get_other_zone(self)
            if other.zone_type is not ZoneType.BLOCKED:
                neighbors.append((other, connection))
        return neighbors


@dataclass
class Connection:
    zone_a: Zone
    zone_b: Zone
    max_link_capacity: int = 1

    @property
    def name(self) -> str:
        return f"{self.zone_a} - {self.zone_b}"

    def get_other_zone(self, zone: Zone) -> Zone:
        if zone is self.zone_a:
            return self.zone_b
        if zone is self.zone_b:
            return self.zone_a
        raise ValueError(
            f"Zone '{zone.name}' is not part of the connection '{self.name}'"
        )


@dataclass
class Drone:
    drone_id: int
    current_zone: Zone
    in_transit_connection: Connection | None = None
    transit_target: Zone | None = None
    turn_remaining = int = 0
    delivered: bool = False

    @property
    def Id(self) -> str:
        return f"D{self.drone_id}"

    def is_in_transit(self) -> bool:
        return self.in_transit_connection is not None


class SimulationMap:
    def __init__(self, nb_drones: int,
                 zones: dict[str, Zone], connections: list[Connection],
                 start_hub: Zone, end_hub: Zone
                 ) -> None:
        self.nb_drones: int = nb_drones
        self.zones: dict[str, Zone] = zones
        self.connections: list[Connection] = connections
        self.start_hub: Zone = start_hub
        self.end_hub: Zone = end_hub
        self.drones: list[Drone] = [Drone(drone_id=i, current_zone=start_hub)
                                    for i in range(1, nb_drones + 1)]

    def is_solvable(self) -> bool:
        visited: set[str] = {self.start_hub.name}
        queue: deque[Zone] = deque([self.start_hub])
        while queue:
            current = queue.popleft()
            if current is self.end_hub:
                return True
            for neighbor, _ in current.get_neighbors():
                if neighbor.name not in visited:
                    visited.add(neighbor.name)
                    queue.append(neighbor)
        return False 
