-- Playlists dont le nom contient "love" (insensible à la casse : Love, LOVE, lovely...).

SELECT *
FROM {{ ref('stg_playlists') }}
WHERE playlist_name ILIKE '%love%'
