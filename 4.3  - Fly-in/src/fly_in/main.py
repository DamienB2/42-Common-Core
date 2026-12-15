import sys
from graph import PathFinder
from parser import MapParseError, MapParser, UnsolvableMapError
from simulation import SimulationEngine


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 src/fly_in/main.py <map_file>", file=sys.stderr)
        sys.exit(1)

    parser = MapParser()
    try:
        sim_map = parser.parse_file(sys.argv[1])
        pathfinder = PathFinder(sim_map)
        engine = SimulationEngine(sim_map, pathfinder)
        turns = engine.run()
    except (OSError, MapParseError, UnsolvableMapError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    for line in turns:
        print(line)
    print(f"\nTotal turns: {len(turns)}")


if __name__ == "__main__":
    main()``

    