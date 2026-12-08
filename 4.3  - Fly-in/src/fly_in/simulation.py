from graph import PathFinder
from models import Connection, Drone, SimulationMap, Zone, ZoneType


class SimulationEngine:
    def __init__(self, sim_map: SimulationMap, pathfinder: PathFinder) -> None:
        self.sim_map = sim_map
        self.pathfinder = pathfinder
        self.turn_count = 0

    def is_finished(self) -> bool:
        return all(drone.delivered for drone in self.sim_map.drones)

    def _get_zone_occupancy(self) -> dict[str, int]:
        occupancy: dict[str, int] = {name: 0 for name in self.sim_map.zones}
        for drone in self.sim_map.drones:
            if not drone.delivered and not drone.is_in_transit:
                occupancy[drone.current_zone.name] += 1
        return occupancy
    
    def _get_incoming_transit_counts(self) -> dict[str, int]:
        incoming: dict[str, int] = {name: 0 for name in self.sim_map.zones}
        for drone in self.sim_map.drones:
            if (not drone.delivered and drone.is_in_transit and drone.transit_target is not None):
                incoming[drone.transit_target.name] += 1
        return incoming

    def _can_enter_neighbor(self, neighbor: Zone, connection: Connection, zone_occupancy: dict[str, int], incoming_transit: dict[str, int], link_usage: dict[str, int]) -> bool:
        if link_usage[connection.name] >= connection.max_link_capacity:
            return False
        if neighbor.is_end:
            return True
        projected_load = (zone_occupancy[neighbor.name] + incoming_transit[neighbor.name])
        return projected_load < neighbor.max_drones

    def _choose_best_move(self, drone: Drone, zone_occupancy: dict[str, int], incoming_transit: dict[str, int], link_usage: dict[str, int]) -> tuple[Zone, Connection] | None:
        current = drone.current_zone
        current_turns, current_priority = self.pathfinder.get_distance(current)

        best_score: tuple[int, int, int, int] = (1 + current_turns, current_priority, 1, 0)
        best_choice: tuple[Zone, Connection] | None = None

        for neighbor, connection in current.get_neighbors():
            if not self._can_enter_neighbor(neighbor, connection, zone_occupancy, incoming_transit, link_usage):
                continue

            move_cost = neighbor.zone_type.movement_cost
            dist_turns, dist_prio = self.pathfinder.get_distance(neighbor)
            prio_delta = -1 if neighbor.zone_type is ZoneType.PRIORITY else 0
            load = (zone_occupancy[neighbor.name] + incoming_transit[neighbor.name])

            candidate_score = (move_cost + dist_turns, dist_prio + prio_delta, 0, load)
            if candidate_score < best_score:
                best_score = candidate_score
                best_choice = (neighbor, connection)

        return best_choice

    def step(self) -> str:
        self.turn_count += 1
        zone_occupancy = self._get_zone_occupancy()
        incoming_transit = self._get_incoming_transit_counts()
        link_usage: dict[str, int] = {connection.name: 0 for connection in self.sim_map.connections}
        moves: list[tuple[int, str]] = []
        landed_ids: set[int] = set()

        # used for transiting drones to a restricted zone
        for drone in self.sim_map.drones:
            if (not drone.delivered and drone.is_in_transit and drone.transit_target is not None):
                target = drone.transit_target
                incoming_transit[target.name] -= 1
                drone.current_zone = target
                drone.is_in_transit = False
                drone.transit_target = None
                drone.in_transit_connection = None
                landed_ids.add(drone.drone_id)

                if target.is_end:
                    drone.delivered = True
                else:
                    zone_occupancy[target.name] += 1

                moves.append((drone.drone_id, f"D{drone.drone_id}-{target.name}"))
      
        # used for not transiting drones (from closest to farthest)
        active_drones = [drone for drone in self.sim_map.drones if not drone.delivered and not drone.is_in_transit and drone.drone_id not in landed_ids]
        active_drones.sort(key=lambda drone: (self.pathfinder.get_distance(drone.current_zone), drone.drone_id))

        for drone in active_drones:
            choice = self._choose_best_move(drone, zone_occupancy, incoming_transit, link_usage)
            if choice is None:
                continue

            neighbor, connection = choice
            zone_occupancy[drone.current_zone.name] -= 1
            link_usage[connection.name] += 1

            if neighbor.zone_type is ZoneType.RESTRICTED and not neighbor.is_end:
                drone.is_in_transit = True
                drone.transit_target = neighbor
                drone.in_transit_connection = connection
                incoming_transit[neighbor.name] += 1
                moves.append((drone.drone_id, f"D{drone.drone_id}-{connection.name}"))
            else:
                drone.current_zone = neighbor
                if neighbor.is_end:
                    drone.delivered = True
                else:
                    zone_occupancy[neighbor.name] += 1
                moves.append((drone.drone_id, f"D{drone.drone_id}-{neighbor.name}"))

        moves.sort(key=lambda item: item[0])
        return " ".join(text for _, text in moves)

    def run(self, max_turn: int = 1000) -> list[str]:
        history: list[str] = []
        while not self.is_finished():
            if self.turn_count >= max_turn:
                raise RuntimeError(f"Simulation exceeded maximum limit of {max_turn} turns")
            turn_output = self.step()
            if turn_output:
                history.append(turn_output)
        return history
