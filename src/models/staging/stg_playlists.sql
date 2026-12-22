-- Playlists (1 ligne par playlist) avec la date de modification convertie en timestamp.

SELECT
    *,
    to_timestamp(modified_at) AS modified_at_ts
FROM {{ source('silver', 'playlists') }}
