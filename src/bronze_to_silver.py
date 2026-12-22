"""
Bronze -> Silver : chaque fichier JSON MPD est converti en deux fichiers Parquet.

    <INPUT_FOLDER>/mpd.slice.0-999.json
        -> <OUTPUT_FOLDER>/mpd.slice.0-999_playlists.parquet
        -> <OUTPUT_FOLDER>/mpd.slice.0-999_tracks.parquet

Les dossiers sont lus dans le fichier .env (INPUT_FOLDER, OUTPUT_FOLDER).

Usage :
    python src/bronze_to_silver.py
"""

import glob
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import cpu_count

import orjson
import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

INPUT_FOLDER = os.environ["INPUT_FOLDER"]
OUTPUT_FOLDER = os.environ["OUTPUT_FOLDER"]

WRITE_OPTS = dict(compression="zstd", compression_level=1)

PLAYLISTS_SCHEMA = pa.schema([
    ("playlist_id", pa.int32()),
    ("playlist_name", pa.string()),
    ("num_tracks", pa.int32()),
    ("num_albums", pa.int32()),
    ("num_followers", pa.int32()),
    ("modified_at", pa.int64()),
])

TRACKS_SCHEMA = pa.schema([
    ("playlist_id", pa.int32()),
    ("track_uri", pa.string()),
    ("track_name", pa.string()),
    ("artist_name", pa.string()),
    ("artist_uri", pa.string()),
    ("album_name", pa.string()),
    ("album_uri", pa.string()),
    ("duration_ms", pa.int64()),
    ("position", pa.int32()),
])

# colonne Parquet -> clé dans le JSON MPD
PLAYLIST_FIELDS = {
    "playlist_id": "pid",
    "playlist_name": "name",
    "num_tracks": "num_tracks",
    "num_albums": "num_albums",
    "num_followers": "num_followers",
    "modified_at": "modified_at",
}

TRACK_FIELDS = {
    "track_uri": "track_uri",
    "track_name": "track_name",
    "artist_name": "artist_name",
    "artist_uri": "artist_uri",
    "album_name": "album_name",
    "album_uri": "album_uri",
    "duration_ms": "duration_ms",
    "position": "pos",
}


def process_json(json_file):
    try:
        with open(json_file, "rb") as f:
            data = orjson.loads(f.read())

        playlists = {col: [] for col in PLAYLISTS_SCHEMA.names}
        tracks = {col: [] for col in TRACKS_SCHEMA.names}

        for playlist in data.get("playlists", []):
            for col, key in PLAYLIST_FIELDS.items():
                playlists[col].append(playlist[key])

            pid = playlist["pid"]
            for track in playlist["tracks"]:
                tracks["playlist_id"].append(pid)
                for col, key in TRACK_FIELDS.items():
                    tracks[col].append(track[key])

        base = os.path.basename(json_file).replace(".json", "")

        pq.write_table(
            pa.Table.from_pydict(tracks, schema=TRACKS_SCHEMA),
            os.path.join(OUTPUT_FOLDER, f"{base}_tracks.parquet"),
            **WRITE_OPTS,
        )
        pq.write_table(
            pa.Table.from_pydict(playlists, schema=PLAYLISTS_SCHEMA),
            os.path.join(OUTPUT_FOLDER, f"{base}_playlists.parquet"),
            **WRITE_OPTS,
        )

    except Exception as e:
        print(f"Erreur avec {json_file}: {e}")


def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    json_files = glob.glob(os.path.join(INPUT_FOLDER, "*.json"))
    num_workers = max(cpu_count() - 1, 1)

    print(f"Utilisation de {num_workers} processus...")
    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        futures = [executor.submit(process_json, f) for f in json_files]
        for _ in tqdm(as_completed(futures), total=len(futures), desc="Playlists en traitement"):
            pass
    print(f"Terminé en {time.perf_counter() - start:.2f}s")


if __name__ == "__main__":
    main()
