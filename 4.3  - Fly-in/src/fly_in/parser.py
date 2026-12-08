from __future__ import annotations
import re
from models import Connection, SimulationMap, Zone, ZoneType


class MapParseError(Exception):
    def __init__(self, line_number: int, message: str) -> None:
        self.line_number = line_number
        super().__init__(f"Line{line_number}: {message}")


class UnsolvableMapError(Exception):
    pass


class MapParser:
    _METADATA_PATTERN = re.compile(r"^\[(.*)\]$")
    _ZONE_PREFIXES = ("start_hub:", "end_hub:", "hub:")

    def parse_file(self, filepath: str) -> SimulationMap:
        try:
            with open(filepath, "r") as file:
                lines = file.readlines()
        except OSError as e:
            raise MapParseError(0, f"Cannot read file '{filepath}': {e}") from e
        return self.parse_lines(lines)

    @staticmethod
    def _strip_comment_line(line: str) -> str:
        comment_line_id = line.find("#")
        if comment_line_id != -1:
            return line[:comment_line_id]
        return line

    @staticmethod
    def _parse_nb_drones(line: str, line_num: int) -> int:
        if not line.startswith("nb_drones:"):
            raise MapParseError(line_num, "The first line defines the number of drones using nb_drones: <number>")

        value_str = line[len("nb_drones:"):].strip()
        try:
            value = int(value_str)
        except ValueError:
            raise MapParseError(line_num, f"Invalid integer for nb_drones: '{value_str}'")

        if value <= 0:
            raise MapParseError(line_num, "nb_drones must be a positive integer")
        return value

    def _extract_metadata(self, text: str, line_num: int) -> tuple[str, str | None]:
        if "[" not in text and "]" not in text:
            return text, None
        bracket_start = text.find("[")
        if bracket_start == -1 or not text.endswith("]"):
            raise MapParseError(line_num, f"Malformed metadata brackets in '{text}'")
        body = text[:bracket_start].strip()
        content = text[bracket_start:].strip()
        match = self._METADATA_PATTERN.match(content)
        if not match or "[" in match.group(1) or "]" in match.group(1):
            raise MapParseError(line_num, f"Invalid metadata block '{content}'")
        return body, match.group(1).strip()

    @staticmethod
    def _parse_metadata(meta_str: str | None, line_num: int) -> dict[str, str]:
        if meta_str is None:
            return {}
        if not meta_str:
            raise MapParseError(line_num, "Empty metadata brackets '[]' are not allowed")
        tags: dict[str, str] = {}
        for arg in meta_str.split():
            if "=" not in arg:
                raise MapParseError(line_num, f"Invalid metadata tag '{arg}'")
            key, val = arg.split("=", 1)
            if not key or not val:
                raise MapParseError(line_num, f"Empty key or value in tag '{arg}'")
            if key in tags:
                raise MapParseError(line_num, f"Duplicate metadata key '{key}'")
            tags[key] = val
        return tags

    @staticmethod
    def _parse_positive_int(val: str, field_name: str, line_num: int) -> int:
        try:
            parsed = int(val)
        except ValueError as e:
            raise MapParseError(line_num, f"'{field_name}' must be an integer, got '{val}'") from e
        if parsed <= 0:
            raise MapParseError(line_num, f"'{field_name}' must be a positive integer, got '{val}'")
        return parsed

    def _parse_zone(self, line: str, line_num: int, existing_zones: dict[str, Zone]) -> Zone:
        prefix, details = line.split(":", 1)
        body, meta_str = self._extract_metadata(details.strip(), line_num)
        parts = body.split()

        if len(parts) != 3:
            raise MapParseError(line_num, f"Expected '<name> <x> <y>', got '{body}'")
        name, x_str, y_str = parts
        if "-" in name:
            raise MapParseError(line_num, f"Zone name '{name}' cannot contain dashes ('-')")
        if name in existing_zones:
            raise MapParseError(line_num, f"Duplicated zone name '{name}'")

        try:
            x = int(x_str)
            y = int(y_str)
        except ValueError as e:
            raise MapParseError(line_num, f"Coordinate must be integers, got '{x_str}', '{y_str}'") from e

        metadata = self._parse_metadata(meta_str, line_num)
        zone_type = ZoneType.NORMAL
        color: str | None = None
        max_drones = 1

        for key, val in metadata.items():
            if key == "zone":
                try:
                    zone_type = ZoneType(val)
                except ValueError as e:
                    raise MapParseError(line_num, f"Invalid zone type '{val}'") from e
            elif key == "color":
                color = val
            elif key == "max_drones":
                max_drones = self._parse_positive_int(val, "max_drones", line_num)
            else:
                raise MapParseError(line_num, f"Unknowm zone metadata key '{key}'")

        return Zone(name, x, y, zone_type, color, max_drones, is_start=(prefix == "start_hub"), is_end=(prefix == "end_hub"))

    def _parse_connection(self, line: str, line_num: int, zones: dict[str, Zone], existing_connection: set[frozenset[str]]) -> Connection:
        details = line[len("connection:"):].strip()
        body, meta_str = self._extract_metadata(details, line_num)
        if " " in body or body.count("-") != 1:
            raise MapParseError(line_num, f"Invalid connection syntax '{body}', expected '<zone1>-<zone2>'")

        name_a, name_b = body.split("-")
        if name_a not in zones:
            raise MapParseError(line_num, f"Undefined zone '{name_a}' in connection")
        if name_b not in zones:
            raise MapParseError(line_num, f"Undefined zone '{name_b}' in connection")
        if name_a == name_b:
            raise MapParseError(line_num, f"Self connection '{body}' is not allowed")

        potential_connection = frozenset({name_a, name_b})
        if potential_connection in existing_connection:
            raise MapParseError(line_num, f"dupliate connection '{body}'")
        existing_connection.add(potential_connection)

        metadata = self._parse_metadata(meta_str, line_num)
        max_link_capacity = 1
        for key, val in metadata.items():
            if key == "max_link_capacity":
                max_link_capacity = self._parse_positive_int(val, "max_link_capacity", line_num)
            else:
                raise MapParseError(line_num, f"Unknown connection metadata key '{key}'")

        zone_a = zones[name_a]
        zone_b = zones[name_b]
        conn = Connection(zone_a, zone_b, max_link_capacity)
        zone_a.add_connection(conn)
        zone_b.add_connection(conn)
        return conn

    def parse_lines(self, lines: list[str]) -> SimulationMap:
        nb_drones: int | None = None
        zones: dict[str, Zone] = {}
        connections: list[Connection] = []
        existing_connection: set[frozenset[str]] = set()
        start_hub: Zone | None = None
        end_hub: Zone | None = None

        for line_num, raw_line in enumerate(lines, start=1):
            line = self._strip_comment_line(raw_line).strip()
            if not line:
                continue

            if nb_drones is None:
                nb_drones = self._parse_nb_drones(line, line_num)
                continue

            if line.startswith(self._ZONE_PREFIXES):
                zone = self._parse_zone(line, line_num, zones)
                if zone.is_start:
                    if start_hub is not None:
                        raise MapParseError(line_num, "Duplicate start_hub definition")
                    start_hub = zone
                elif zone.is_end:
                    if end_hub is not None:
                        raise MapParseError(line_num, "Duplicate end_hub definition")
                    end_hub = zone
                zones[zone.name] = zone
            elif line.startswith("connection:"):
                conn = self._parse_connection(line, line_num, zones, existing_connection)
                connections.append(conn)
            else:
                raise MapParseError(line_num, f"Unknown directive in '{line}'")

        if nb_drones is None:
            raise MapParseError(1, "Missing 'nb_drones' definition")
        if start_hub is None:
            raise MapParseError(len(lines), "Missing 'start_hub' definition")
        if end_hub is None:
            raise MapParseError(len(lines), "Missing 'end_hub' definition")

        sim_map = SimulationMap(
            nb_drones=nb_drones,
            zones=zones,
            connections=connections,
            start_hub=start_hub,
            end_hub=end_hub
        )
        if not sim_map.is_solvable():
            raise UnsolvableMapError(f"No valid path connects '{start_hub.name}' to '{end_hub.name}'")

        return sim_map
