from __future__ import annotations
from models import Connection, SimulationMap, Zone, ZoneType


class MapParseError(Exception):
    def __init__(self, line_number: int, message: str) -> None:
        self.line_number = line_number
        super().__init__(f"Line{line_number}: {message}")


class MapParser:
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
