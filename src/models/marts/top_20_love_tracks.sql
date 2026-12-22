-- Top 20 des titres qui apparaissent dans le plus grand nombre de playlists "love".

SELECT
    t.track_uri,
    t.track_name,
    t.artist_name,
    count(DISTINCT t.playlist_id) AS nb_playlists,
    count(*)                      AS nb_occurrences
FROM {{ ref('stg_tracks') }} AS t
INNER JOIN {{ ref('int_love_playlists') }} AS p USING (playlist_id)
GROUP BY t.track_uri, t.track_name, t.artist_name
ORDER BY nb_playlists DESC, nb_occurrences DESC
LIMIT 20
