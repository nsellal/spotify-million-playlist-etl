-- Top 20 des artistes qui apparaissent dans le plus grand nombre de playlists "love".

WITH love_tracks AS (
    -- Morceaux appartenant à une playlist dont le nom contient "love"
    SELECT
        t.playlist_id,
        t.track_uri,
        t.artist_uri,
        t.artist_name
    FROM {{ ref('stg_tracks') }} AS t
    INNER JOIN {{ ref('int_love_playlists') }} AS p USING (playlist_id)
),

artist_stats AS (
    -- Regroupement par artist_uri (identifiant unique) pour ne pas fusionner des homonymes
    SELECT
        artist_uri,
        any_value(artist_name)       AS artist_name,
        count(DISTINCT playlist_id)  AS nb_playlists,
        count(*)                     AS nb_occurrences,
        count(DISTINCT track_uri)    AS nb_titres_distincts
    FROM love_tracks
    GROUP BY artist_uri
)

SELECT *
FROM artist_stats
ORDER BY nb_playlists DESC, nb_occurrences DESC
LIMIT 20
