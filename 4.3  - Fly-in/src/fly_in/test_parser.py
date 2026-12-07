import glob
from parser import MapParseError, MapParser, UnsolvableMapError


def test_all_subject_maps() -> None:
    parser = MapParser()
    map_files = sorted(glob.glob("src/maps/**/*.txt", recursive=True))

    if not map_files:
        print("Aucune carte trouvée dans src/fly_in/maps/")
        return

    for filepath in map_files:
        try:
            sim_map = parser.parse_file(filepath)
            print(
                f"[OK] {filepath} -> {sim_map.nb_drones} drones, "
                f"{len(sim_map.zones)} zones, "
                f"{len(sim_map.connections)} connexions"
            )
        except (MapParseError, UnsolvableMapError) as exc:
            print(f"[ERREUR] {filepath} -> {exc}")


if __name__ == "__main__":
    test_all_subject_maps()
    print("-" * 40)
