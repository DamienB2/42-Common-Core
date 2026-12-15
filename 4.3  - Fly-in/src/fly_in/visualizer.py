import pygame
from pathlib import Path
from __future__ import annotations
from simulation import SimulationEngine
from models import SimulationMap, Zone, ZoneType

STEP_EVENT = pygame.USEREVENT + 1


class PygameVisualizer:
    def __init__(self, sim_map: SimulationMap, engine = SimulationEngine, width: int = 1200, height: int = 800) -> None:
        self.sim_map = sim_map
        self.engine = engine
        self.width = width
        self.height = height
        self.margin = 100
        self.paused = False
        self.turn_delay_ms = 350

        pygame.init()
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Fly-In")
        self.clock = pygame.time.Clock()
        self.font_sm = pygame.font.SysFont("monospace", 13, bold=True)
        self.font_md = pygame.font.SysFont("monospace", 13, bold=True)
        self.zone_positions = self._compute_screen_positions()
        pygame.time.set_timer(STEP_EVENT, self.turn_delay_ms)
        asset_path = Path(__file__).parent / "assests" / "drone.png"
        self.drone_sprite: pygame.Surface | None = None
        if asset_path.exists():
            raw_img = pygame.image.load(str(asset_path)).convert_alpha()
            self.drone_sprite = pygame.transform.smoothscale(raw_img, (28, 28))

    def _compute_screen_positions(self) -> dict[str, pygame.Vector2]:
        xs = [z.x for z in self.sim_map.zones.values()]
        ys = [z.y for z in self.sim_map.zones.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(xs)

        span_x = max(1, max_x - min_x)
        span_y = max(1, max_y - min_y)
        usable_w = self.width - 2 * self.margin
        usable_h = self.height - 2 * self.margin - 40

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
        if zone.color:
            if zone.color.lower() == "rainbow":
                color = pygame.Color(0)
                hue = ((pygame.time.get_ticks() / 10.0) + (zone.x + zone.y) * 18) % 360
                color.hsva = (hue, 85, 100, 100)
                return color
            try:
                return pygame.color(zone.color)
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
        return pygame.color("slategray")

    def _draw_connections(self) -> None:
        for conn in self.sim_map.connections:
            p1 = self.zone_positions[conn.zone_a.name]
            p2 = self.zone_positions[conn.zone_b.name]
            thickness = min(8, 2 + conn.max_link_capacity)
            pygame.draw.line(self.screen, pygame.Color("gray35"), p1, p2, thickness)

    def _draw_zones(self) -> None:
        for zone in self.sim_map.zones.values():
            pos = self.zone_positions[zone.name]
            color = self._resolve_color(zone)
            radius = 24 if (zone.is_start or zone.is_end) else 19

            pygame.draw.circle(self.screen, color, pos, radius)
            border_color = pygame.Color("white")
            if zone.zone_type is ZoneType.RESTRICTED:
                border_color = pygame.Color("gold")
            elif zone.zone_type is ZoneType.PRIORITY:
                border_color = pygame.color("deepskyblue")
            pygame.draw.circle(self.screen, border_color, pos, radius, 2)

    def _draw_drones(self) -> None:
        by_zone: dict[str, list[str]] = {name: [] for name in self.sim_map.zones}

        for drone in self.sim_map.drones:
            if drone.delivered:
                continue
            if drone.is_in_transit and drone.in_transit_connection is not None:
                p1 = self.zone_positions[drone.in_transit_connection.zone_a.name]
                p2 = self.zone_positions[drone.in_transit_connection.zone_b.name]
                self._draw_drone_badge(drone.Id, p1.lerp(p2, 0.5), pygame.Color("gold"))
            else:
                by_zone[drone.current_zone.name].append(drone.Id)

        for zone_name, labels in by_zone.items():
            if not labels:
                continue
            center = self.zone_positions[zone_name]
            count = len(labels)
            for idx, drone_label in enumerate(labels):
                if count == 1:
                    pos = center
                else:
                    spread = min(22, 8 + count * 2)
                    offset = pygame.Vector2(spread, 0).rotate((360.0 * idx) / count)
                    pos = center + offset
                self._draw_drone_badge(drone_label, pos, pygame.Color("white"))

    def _draw_drone_badge(self, text: str, pos: pygame.Vector2, bg: pygame.Color) -> None:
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
