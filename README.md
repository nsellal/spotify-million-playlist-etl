# Spotify Million Playlist Dataset : pipeline ETL en architecture médaillon

Cas pratique ETL du M1 Big Data & IA (Sup de Vinci Bordeaux).

**Question posée :** comment traiter sur un ordinateur portable un jeu de données de 31 Go
(1 million de playlists, environ 66 millions de lignes de morceaux) pour répondre à des
questions simples, par exemple quels titres reviennent le plus dans les playlists « love » ?

## Résultats

Le pipeline construit 9 modèles dbt et passe 22 tests de qualité (`dbt build`).

**Titres les plus présents dans les playlists dont le nom contient « love »** (8 645 playlists) :

| Rang | Titre | Artiste | Playlists |
|---:|---|---|---:|
| 1 | Thinking Out Loud | Ed Sheeran | 1 082 |
| 2 | All of Me | John Legend | 1 020 |
| 3 | I'm Yours | Jason Mraz | 705 |
| 4 | I Won't Give Up | Jason Mraz | 701 |
| 5 | A Thousand Years | Christina Perri | 677 |

**Durée des titres populaires** : la durée médiane reste autour de 3 min 45 s, du top 10 jusqu'à
l'ensemble des 2 262 292 titres distincts. La moyenne, elle, passe de 3 min 45 s (top 10)
à 4 min 08 s (tous les titres) : quelques titres très longs tirent la moyenne vers le haut.

Les résultats sont explorables dans un dashboard Streamlit.

## Architecture

```
bronze/   1 000 fichiers JSON bruts (~31 Go)
   │  src/bronze_to_silver.py : conversion en Parquet, en parallèle sur tous les cœurs
   ▼
silver/   2 000 fichiers Parquet (~2,6 Go) : playlists (1 M lignes) et morceaux (~66 M lignes)
   │  dbt + DuckDB : staging → intermediate → marts
   ▼
gold/     warehouse.duckdb : tables finales lues par le dashboard Streamlit
```

Lignage dbt :

```
silver.playlists → stg_playlists → int_love_playlists ─┐
                                                       ├→ top_20_love_tracks
                                                       ├→ top_20_love_artists
silver.tracks    → stg_tracks ─────────────────────────┤
                              ├→ int_track_popularity → duree_moyenne_top_tracks
                              ├→ beyonce_tracks
                              └→ drake_tracks
```

Choix notables :

- **Parquet plutôt que JSON** : les requêtes DuckDB lisent directement les fichiers Parquet,
  sans charger 66 millions de lignes en mémoire.
- **Vues pour staging et intermediate, tables pour les marts** : seuls les résultats finaux sont matérialisés.
- **Filtrer les artistes par identifiant, pas par nom** : un filtre sur « Drake » capte aussi
  Nick Drake, Drake Bell et cinq autres artistes nommés exactement « Drake ».

## Organisation du dépôt

```
src/bronze_to_silver.py   ETL Python bronze → silver (multi-processus)
src/models/               modèles dbt (staging, intermediate, marts) et tests (schema.yml)
src/dashboard.py          dashboard Streamlit
dbt_project.yml           projet dbt
profiles.yml              profil DuckDB local
```

## Installation et exécution

Les données ne sont pas incluses : le Spotify Million Playlist Dataset se télécharge sur
[AIcrowd](https://www.aicrowd.com/challenges/spotify-million-playlist-dataset-challenge)
et sa licence interdit de le redistribuer. Placer les 1 000 fichiers JSON dans `bronze/`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

python src/bronze_to_silver.py          # bronze → silver
ulimit -n 4096                          # macOS : DuckDB ouvre 2 000 fichiers Parquet à la fois
dbt build --profiles-dir .              # silver → gold, avec les tests
streamlit run src/dashboard.py          # http://localhost:8501
```

## Limites

- Le filtre « love » repose sur le nom de la playlist (`ILIKE '%love%'`) : il inclut aussi « lovely » ou « loved ».
- Les 2 000 petits fichiers Parquet obligent à relever la limite de fichiers ouverts sur macOS ;
  les compacter en quelques gros fichiers simplifierait l'exécution.
