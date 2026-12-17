"""Pygame visualizer for the Fly-in simulation."""

from __future__ import annotations

import copy
import math
from pathlib import Path

import pygame

from models import Drone, SimulationMap, Zone, ZoneType
from simulation import SimulationEngine

STEP_EVENT = pygame.USEREVENT + 1


class PygameVisualizer:
    """Display the simulation and let the user replay it turn by turn."""

    def __init__(self, sim_map: SimulationMap, engine: SimulationEngine,
                 width: int = 1200, height: int = 800) -> None:
        """Open the window. The simulation starts paused."""
        self.sim_map = sim_map
        self.engine = engine
        self.width = width
        self.height = height
        self.margin = 100
        self.paused = True
        self.turn_delay_ms = 1000
        # history[n] = (drones, moves) as they were after turn n
        self.history: list[tuple[list[Drone], str]] = []
        self._save_state("")
        # positions the drones are flying from, and when they left
        self.previous_places: dict[str, pygame.Vector2] = {}
        self.anim_start = 0

        pygame.init()
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Fly-In")
        self.clock = pygame.time.Clock()
        self.font_sm = pygame.font.SysFont("monospace", 13, bold=True)
        self.font_md = pygame.font.SysFont("monospace", 13, bold=True)
        self.font_xs = pygame.font.SysFont("monospace", 11, bold=True)
        self.zone_positions = self._compute_screen_positions()
        asset_path = Path(__file__).parent / "assets" / "drone.png"
        self.drone_sprite: pygame.Surface | None = None
        self.small_sprite: pygame.Surface | None = None
        if asset_path.exists():
            raw_img = pygame.image.load(str(asset_path)).convert_alpha()
            self.drone_sprite = pygame.transform.smoothscale(raw_img, (50, 50))
            self.small_sprite = pygame.transform.smoothscale(raw_img, (26, 26))

    # ---------------------------------------------------------- history

    def _save_state(self, moves: str) -> None:
        """Store a copy of every drone for the current turn."""
        drones = [copy.copy(drone) for drone in self.sim_map.drones]
        self.history.append((drones, moves))

    def _load_state(self, turn: int) -> None:
        """Put the drones back as they were after the given turn."""
        drones, _ = self.history[turn]
        self.sim_map.drones[:] = [copy.copy(drone) for drone in drones]
        self.engine.turn_count = turn

    def _animate(self) -> None:
        """Remember the current positions before changing turn."""
        self.previous_places = self._drone_places()
        self.anim_start = pygame.time.get_ticks()

    def _step_forward(self) -> None:
        """Replay the next saved turn, or compute it if it is new."""
        if (self.engine.turn_count + 1 >= len(self.history)
                and self.engine.is_finished()):
            return
        self._animate()
        next_turn = self.engine.turn_count + 1
        if next_turn < len(self.history):
            self._load_state(next_turn)
        else:
            moves = self.engine.step()
            self._save_state(moves)
            if moves:
                print(moves)

    def _step_back(self) -> None:
        """Go back one turn and pause."""
        self.paused = True
        if self.engine.turn_count > 0:
            self._animate()
            self._load_state(self.engine.turn_count - 1)

    def _restart(self) -> None:
        """Go back to the first turn and pause."""
        self.paused = True
        self.previous_places = {}
        self._load_state(0)

    # ---------------------------------------------------------- drawing

    def _compute_screen_positions(self) -> dict[str, pygame.Vector2]:
        """Convert map coordinates to screen coordinates."""
        xs = [z.x for z in self.sim_map.zones.values()]
        ys = [z.y for z in self.sim_map.zones.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        span_x = max(1, max_x - min_x)
        span_y = max(1, max_y - min_y)
        usable_w = self.width - 2 * self.margin
        usable_h = self.height - self.margin - 40 - 190

        positions: dict[str, pygame.Vector2] = {}
        for name, zone in self.sim_map.zones.items():
            nx = (zone.x - min_x) / span_x if max_x != min_x else 0.5
            ny = (zone.y - min_y) / span_y if max_y != min_y else 0.5
            sx = self.margin + nx * usable_w
            sy = self.margin + 40 + ny * usable_h
            positions[name] = pygame.Vector2(sx, sy)
        return positions

    @staticmethod
    def _resolve_color(zone: Zone) -> pygame.Color:
        """Choose the color used to draw a zone."""
        if zone.color:
            if zone.color.lower() == "rainbow":
                color = pygame.Color(0)
                ticks = pygame.time.get_ticks() / 10.0
                hue = (ticks + (zone.x + zone.y) * 18) % 360
                color.hsva = (hue, 85, 100, 100)
                return color
            try:
                return pygame.Color(zone.color)
            except ValueError:
                pass
        if zone.is_start:
            return pygame.Color("mediumseagreen")
        if zone.is_end:
            return pygame.Color("crimson")
        if zone.zone_type is ZoneType.BLOCKED:
            return pygame.Color("dimgray")
        if zone.zone_type is ZoneType.RESTRICTED:
            return pygame.Color("darkorange")
        if zone.zone_type is ZoneType.PRIORITY:
            return pygame.Color("dodgerblue")
        return pygame.Color("slategray")

    def _draw_connections(self) -> None:
        """Draw one parallel line per drone a connection can carry."""
        for conn in self.sim_map.connections:
            p1 = self.zone_positions[conn.zone_a.name]
            p2 = self.zone_positions[conn.zone_b.name]
            direction = p2 - p1
            if direction.length_squared() == 0:
                continue
            # unit vector perpendicular to the connection
            normal = pygame.Vector2(-direction.y, direction.x).normalize()
            count = min(5, conn.max_link_capacity)
            for i in range(count):
                offset = normal * ((i - (count - 1) / 2) * 7)
                pygame.draw.line(self.screen, pygame.Color("gray55"),
                                 p1 + offset, p2 + offset, 2)

    def _draw_zones(self) -> None:
        """Draw a circle for every zone."""
        for zone in self.sim_map.zones.values():
            pos = self.zone_positions[zone.name]
            color = self._resolve_color(zone)
            radius = 24 if (zone.is_start or zone.is_end) else 19

            pygame.draw.circle(self.screen, color, pos, radius)
            border_color = pygame.Color("white")
            if zone.zone_type is ZoneType.RESTRICTED:
                border_color = pygame.Color("gold")
            elif zone.zone_type is ZoneType.PRIORITY:
                border_color = pygame.Color("deepskyblue")
            pygame.draw.circle(self.screen, border_color, pos, radius, 2)

    def _drone_places(self) -> dict[str, pygame.Vector2]:
        """Return where each drone stands on the map for this turn."""
        places: dict[str, pygame.Vector2] = {}
        by_zone: dict[str, list[str]] = {}
        for drone in self.sim_map.drones:
            link = drone.in_transit_connection
            if drone.is_in_transit and link is not None:
                p1 = self.zone_positions[link.zone_a.name]
                p2 = self.zone_positions[link.zone_b.name]
                places[drone.Id] = p1.lerp(p2, 0.5)
            else:
                by_zone.setdefault(drone.current_zone.name, []).append(
                    drone.Id)

        for zone_name, labels in by_zone.items():
            zone = self.sim_map.zones[zone_name]
            center = self.zone_positions[zone_name]
            count = len(labels)
            alone = count == 1 or zone.is_start or zone.is_end
            for idx, label in enumerate(labels):
                offset = pygame.Vector2()
                if not alone:
                    spread = min(22, 8 + count * 2)
                    offset = pygame.Vector2(spread, 0).rotate(
                        (360.0 * idx) / count)
                places[label] = center + offset
        return places

    def _progress(self) -> float:
        """Return how far the current animation is, from 0 to 1."""
        duration = min(700.0, self.turn_delay_ms * 0.7)
        elapsed = pygame.time.get_ticks() - self.anim_start
        return min(1.0, elapsed / duration)

    def _draw_drones(self) -> None:
        """Draw moving drones on the map and waiting ones in panels."""
        places = self._drone_places()
        t = self._progress()
        eased = t * t * (3 - 2 * t)  # slow start and slow stop
        panels: dict[str, list[str]] = {
            self.sim_map.start_hub.name: [],
            self.sim_map.end_hub.name: [],
        }

        for drone in self.sim_map.drones:
            target = places[drone.Id]
            origin = self.previous_places.get(drone.Id, target)
            moving = t < 1.0 and origin != target
            zone = drone.current_zone
            on_panel = not drone.is_in_transit and (
                zone.is_start or zone.is_end)
            if on_panel and not moving:
                panels[zone.name].append(drone.Id)
                continue
            pos = origin.lerp(target, eased) if moving else target
            color = "gold" if drone.is_in_transit else "white"
            self._draw_drone_badge(drone.Id, pos, pygame.Color(color))

        for zone_name, labels in panels.items():
            if labels:
                self._draw_drone_grid(self.sim_map.zones[zone_name], labels)

    def _draw_drone_grid(self, zone: Zone, labels: list[str]) -> None:
        """Show start/end drones in a panel below the map."""
        cell_w, cell_h = 34, 40
        cols = max(12, math.ceil(math.sqrt(len(labels) * 5)))
        rows = math.ceil(len(labels) / cols)
        grid = pygame.Surface((cols * cell_w + 8, rows * cell_h + 8))
        grid.fill(pygame.Color("gray85"))

        for idx, label in enumerate(labels):
            row, col = divmod(idx, cols)
            x = 4 + col * cell_w + cell_w // 2
            y = 4 + row * cell_h
            if self.small_sprite is not None:
                grid.blit(self.small_sprite,
                          self.small_sprite.get_rect(midtop=(x, y)))
            else:
                pygame.draw.circle(grid, pygame.Color("gray30"),
                                   (x, y + 13), 10)
            surf = self.font_xs.render(label, True, pygame.Color("gray10"))
            grid.blit(surf, surf.get_rect(midtop=(x, y + 26)))

        # shrink very large fleets so that every drone stays on screen
        area_w, area_h = self.width // 2 - 30, 136
        scale = min(1.0, area_w / grid.get_width(),
                    area_h / grid.get_height())
        if scale < 1.0:
            grid = pygame.transform.smoothscale_by(grid, scale)

        left = 20 if zone.is_start else self.width - 20 - grid.get_width()
        rect = grid.get_rect(topleft=(left, self.height - 150))
        self.screen.blit(grid, rect)
        color = self._resolve_color(zone)
        pygame.draw.rect(self.screen, color, rect, 3)
        title = self.font_md.render(f"{zone.name}: {len(labels)}", True,
                                    color)
        self.screen.blit(title, title.get_rect(bottomleft=(left,
                                                           rect.top - 4)))

    def _draw_drone_badge(self, text: str, pos: pygame.Vector2,
                          bg: pygame.Color) -> None:
        """Draw one drone with its identifier."""
        if self.drone_sprite is not None:
            rect = self.drone_sprite.get_rect(center=pos)
            self.screen.blit(self.drone_sprite, rect)
            surf = self.font_sm.render(text, True, bg)
            self.screen.blit(surf, surf.get_rect(midbottom=rect.midtop))
            return

        pygame.draw.circle(self.screen, bg, pos, 11)
        pygame.draw.circle(self.screen, pygame.Color("gray10"), pos, 11, 2)
        surf = self.font_sm.render(text, True, pygame.Color("gray10"))
        self.screen.blit(surf, surf.get_rect(center=pos))

    def _draw_hud(self) -> None:
        """Draw the status line, the controls and the last moves."""
        delivered = sum(1 for d in self.sim_map.drones if d.delivered)
        total = len(self.sim_map.drones)
        if self.engine.is_finished():
            status = "FINISHED (R to restart)"
        elif self.paused:
            status = "PAUSED (SPACE to start)"
        else:
            status = "RUNNING"
        lines = [
            (f"Turn: {self.engine.turn_count} | "
             f"Delivered: {delivered}/{total} | State: {status} | "
             f"Delay: {self.turn_delay_ms} ms", "gray95"),
            ("[SPACE] Play/Pause  [LEFT/RIGHT] Back/Forward  "
             "[UP/DOWN] Faster/Slower  [R] Restart  [ESC] Quit", "gray70"),
        ]
        moves = self.history[self.engine.turn_count][1]
        if moves:
            lines.append((f"Moves: {moves[:130]}", "lightgreen"))
        for index, (text, color) in enumerate(lines):
            surf = self.font_md.render(text, True, pygame.Color(color))
            self.screen.blit(surf, (20, 12 + index * 22))

    # ---------------------------------------------------------- main loop

    def _set_timer(self) -> None:
        """(Re)start the automatic step timer."""
        pygame.time.set_timer(STEP_EVENT, self.turn_delay_ms)

    def _handle_key(self, key: int) -> None:
        """React to a key press."""
        if key == pygame.K_SPACE:
            self.paused = not self.paused
            self._set_timer()
        elif key == pygame.K_RIGHT:
            self._step_forward()
            self._set_timer()
        elif key == pygame.K_LEFT:
            self._step_back()
        elif key == pygame.K_r:
            self._restart()
        elif key == pygame.K_UP:
            self.turn_delay_ms = max(200, self.turn_delay_ms - 200)
            self._set_timer()
        elif key == pygame.K_DOWN:
            self.turn_delay_ms = min(3000, self.turn_delay_ms + 200)
            self._set_timer()

    def run(self) -> None:
        """Run the window until the user quits."""
        running = True
        self._set_timer()

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == STEP_EVENT:
                    if not self.paused:
                        self._step_forward()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    else:
                        self._handle_key(event.key)

            self.screen.fill(pygame.Color("gray12"))
            self._draw_connections()
            self._draw_zones()
            self._draw_drones()
            self._draw_hud()
            pygame.display.flip()
            self.clock.tick(60)
        # so that the total printed by main.py is the furthest turn reached
        self._load_state(len(self.history) - 1)
        pygame.quit()