import sys
from graph import PathFinder
from parser import MapParseError, MapParser, UnsolvableMapError
from simulation import SimulationEngine


def main() -> None:
    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    no_gui = "--no-gui" in sys.argv[1:]

    if len(args) != 1:
        print(
            "Usage: python3 src/fly_in/main.py <map_file> [--no-gui]",
            file=sys.stderr,
        )
        sys.exit(1)

    parser = MapParser()
    try:
        sim_map = parser.parse_file(args[0])
        pathfinder = PathFinder(sim_map)
        engine = SimulationEngine(sim_map, pathfinder)

        if not no_gui:
            from visualizer import PygameVisualizer

            viz = PygameVisualizer(sim_map, engine)
            viz.run()
            print(f"\nTotal turns: {engine.turn_count}")
            return

        turns = engine.run()
    except (OSError, MapParseError, UnsolvableMapError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    for line in turns:
        print(line)
    print(f"\nTotal turns: {len(turns)}")


if __name__ == "__main__":
    main()