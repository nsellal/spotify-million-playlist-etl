-- Morceaux des playlists (1 ligne par morceau dans une playlist) avec la durée en secondes et au format h:mm:ss.

SELECT
    *,
    duration_ms / 1000 AS duration_s,
    printf('%d:%02d:%02d',
        duration_ms // 3600000,
        (duration_ms // 60000) % 60,
        (duration_ms // 1000) % 60
    ) AS duration_repr
FROM {{ source('silver', 'tracks') }}
