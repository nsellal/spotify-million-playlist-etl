-- Une ligne par titre (track_uri) avec sa durée, son nombre de playlists et son rang de popularité.

WITH track_stats AS (
    -- Agrégation de toutes les apparitions d'un titre dans les playlists
    SELECT
        track_uri,
        any_value(track_name)        AS track_name,
        any_value(artist_name)       AS artist_name,
        avg(duration_ms)             AS duration_ms,
        count(DISTINCT playlist_id)  AS nb_playlists,
        count(*)                     AS nb_occurrences
    FROM {{ ref('stg_tracks') }}
    GROUP BY track_uri
)

SELECT
    *,
    -- Rang unique : nb_playlists puis nb_occurrences, track_uri pour un ordre déterministe
    row_number() OVER (
        ORDER BY nb_playlists DESC, nb_occurrences DESC, track_uri
    ) AS rang_popularite
FROM track_stats
