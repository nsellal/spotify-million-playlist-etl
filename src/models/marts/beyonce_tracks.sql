-- Toutes les apparitions de titres de Beyoncé dans les playlists (1 ligne par morceau dans une playlist).

-- Filtre sur artist_uri : un filtre sur le nom capterait des homonymes (« The Beyoncé Experience »…)
SELECT *
FROM {{ ref('stg_tracks') }}
WHERE artist_uri = 'spotify:artist:6vWDO969PvNqNYHIOW5v0m'
