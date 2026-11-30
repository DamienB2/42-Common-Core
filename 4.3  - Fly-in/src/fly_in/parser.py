from __future__ import annotations
import re
from models import Connection, SimulationMap, Zone, ZoneType


class MapParseError(Exception):
    def __init__(self, line_number: int, message: str) -> None:
        self.line_number = line_number
        super().__init__(f"Line{line_number}: {message}")


class MapParser:
    _METADATA_PATTERN = re.compile(r"^\[(.*)\]$")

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
            if not key:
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

    def _parse_zone_line(self, line: str, line_num: int, existing_zones: dict[str, Zone]) -> Zone:
        prefix, details = line.split(":", 1)
