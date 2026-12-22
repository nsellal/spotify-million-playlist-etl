-- Toutes les apparitions de titres de Drake dans les playlists (1 ligne par morceau dans une playlist).

-- Filtre sur artist_uri : un filtre sur le nom capterait les homonymes (Nick Drake, Drake Bell, autres « Drake »…)
SELECT *
FROM {{ ref('stg_tracks') }}
WHERE artist_uri = 'spotify:artist:3TVXtAsR1Inumwj472S9r4'
